"""Build a Reason combinator (.cmb) holding External MIDI Instrument devices with mapped controls.

The format was worked out from sample files saved by Reason; template.cmb is the
single-instrument sample. Everything not described here is copied from it unchanged.
"""
import os
import struct
import iff

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, 'template.cmb')

FIRST_SWITCH_ID = 33          # control ids 1-32 are knobs, 33-64 are switches
CONTROL_SLOTS = 64
FIRST_DEVICE_ID = 4           # id of the first instrument in the samples
FIRST_COPY_ID = 7             # ids 5 and 6 are taken (the header holds 6), copies start at 7
ROW_TOLERANCE = 30            # knobs whose y differs by less than this share a row
LAYOUT_TRAILER_SIZE = 22      # constant bytes that end the body after the layout items
TARGET_RECEIVE_NOTES = 0xFFFFFFFE
SECTION_1 = b'\xbc\x01\x00\x00\x00'   # 5-byte header that opens a list section
SECTION_2 = b'\xbc\x02\x00\x00\x00'   # 5-byte header that opens a table section


def u32(n):
    return struct.pack('>I', n & 0xFFFFFFFF)


def text(s):
    b = s.encode('ascii')
    return u32(len(b)) + b


# ---- instrument targets (what a control can be mapped to) --------------------------

def target_id_and_name(target):
    """Return (id, name stored in the file, default range) for a target name such as 'CC 25'."""
    if target == 'Midi Channel':
        return 3000, target, (0, 15)
    if target == 'Program Change':
        return 3002, target, (0, 127)
    if target.startswith('CC '):
        return 3003 + int(target[3:]), target, (0, 127)
    if target == 'Pitch Bend':
        return 3123, target, (-8192, 8191)
    if target == 'Aftertouch':
        return 3124, target, (0, 127)
    if target.startswith('CV Scale '):
        return 3135 + int(target[9:]), target, (0, 127)
    if target == 'Receive Notes':
        return TARGET_RECEIVE_NOTES, None, (0, 1)
    raise ValueError('unknown target: ' + target)


class Mapping:
    """One control driving one target on one instrument (device_index counts from 0)."""
    def __init__(self, device_index, target, target_range=None):
        self.device_index = device_index
        self.target = target
        self.id, self.file_name, default_range = target_id_and_name(target)
        self.range = target_range or default_range


class Control:
    """A knob (id 1-32) or switch (id 33-64) on the combinator's programmer panel."""
    def __init__(self, id, name=None, x=None, y=None, mappings=()):
        self.id = id
        self.name = name
        self.x = x
        self.y = y
        self.mappings = list(mappings)


# ---- body sections -------------------------------------------------------------------

def mapping_record(control, m):
    low, high = m.range
    return u32(control.id) + u32(m.id) + u32(low) + u32(high) + u32(0) + u32(127)


def device_mapping_blocks(device_ids, controls):
    out = b''
    for index, dev_id in enumerate(device_ids):
        records = [mapping_record(c, m) for c in controls for m in c.mappings
                   if m.device_index == index]
        out += u32(dev_id) + b'\x00\x7f\x00\x7f\x01' + u32(0) + b'?' + u32(len(records))
        out += b''.join(records)
    return out


def device_name_table(device_ids, controls):
    out = u32(len(device_ids))
    for index, dev_id in enumerate(device_ids):
        named = {m.id: m.file_name for c in controls for m in c.mappings
                 if m.device_index == index and m.file_name}
        out += u32(dev_id) + u32(len(named))
        for tid in sorted(named):
            out += u32(tid) + b'\x00' + text(named[tid])
    return out


def control_name_table(controls):
    names = {c.id: c.name for c in controls if c.name}
    out = b''
    for slot in range(1, CONTROL_SLOTS + 1):
        if slot in names:
            out += u32(slot) + b'\x01' + text(names[slot])
        else:
            out += u32(slot) + b'\x00' + u32(0)
    return out


def knob_layout_item(c):
    return u32(1) + u32(2) + u32(0) + u32(1) + u32(c.id) + u32(c.x) + u32(c.y) + b'\x01' + u32(0) + u32(3)


def switch_layout_item(c):
    return u32(0) + u32(1) + u32(1) + u32(c.id) + u32(c.x) + u32(c.y) + b'\x01' + u32(0) + u32(3)


# ---- template handling ---------------------------------------------------------------

LAYOUT_COUNT_MARKER = b'MOD' + SECTION_2


def split_template_layout(body):
    """Return (before the layout's item count, item count, items, trailer) of the template body."""
    pos = body.index(LAYOUT_COUNT_MARKER) + len(LAYOUT_COUNT_MARKER)
    count = struct.unpack('>I', body[pos:pos + 4])[0]
    items = body[pos + 4:len(body) - LAYOUT_TRAILER_SIZE]
    return body[:pos], count, items, body[len(body) - LAYOUT_TRAILER_SIZE:]


WHEEL_ITEM_COUNT = 2          # the pitch and mod wheels come first in every layout


def knob_row_count(controls):
    """Number of rows the knobs sit in; the programmer panel is one unit high per row."""
    rows = []
    for y in sorted(c.y for c in controls if c.x is not None and c.id < FIRST_SWITCH_ID):
        if not rows or y - rows[-1] >= ROW_TOLERANCE:
            rows.append(y)
    return max(1, len(rows))


def layout_section(template_body, controls, panel_height):
    """Layout of the programmer panel: the template's wheels, then every control that has a position."""
    head, _, items, trailer = split_template_layout(template_body)
    first_knob = knob_layout_item(Control(1, x=0, y=0))[:20]
    wheels = items[:items.index(first_knob)]
    placed = [c for c in controls if c.x is not None]
    added = b''.join(knob_layout_item(c) if c.id < FIRST_SWITCH_ID else switch_layout_item(c)
                     for c in placed)
    return (head[head.index(u32(5) + b'PITCH'):]
            + u32(WHEEL_ITEM_COUNT + len(placed)) + wheels + added + u32(panel_height) + trailer[4:])


def device_desc(template_desc, dev_id, name):
    head = template_desc[:6]
    old_len = struct.unpack('>I', template_desc[10:14])[0]
    tail = template_desc[14 + old_len:]
    return head + u32(dev_id) + text(name) + tail


def build_body(template_body, device_ids, controls, panel_height):
    return (b'\xbc\x05\x00\x00\x00\xbc\x05\x00\x00\x00'
            + u32(len(device_ids)) + device_mapping_blocks(device_ids, controls)
            + u32(1) + u32(2) + u32(3) + u32(4)
            + SECTION_1 + device_name_table(device_ids, controls)
            + SECTION_2 + u32(CONTROL_SLOTS) + control_name_table(controls)
            + layout_section(template_body, controls, panel_height))


def set_device_value(parm, property_name, value):
    """Set the stored value of one instrument property (a record is: name, 01, value, 4 more bytes)."""
    name = text(property_name)[3:]          # length byte + name, as stored in the instrument
    at = parm.index(name) + len(name) + 1
    return parm[:at] + u32(value) + parm[at + 4:]


def build_combinator(patch_name, device_names, controls, device_ids=None, device_values=None,
                     panel_height=None):
    """Return the root Chunk of a combinator with one instrument per name in device_names.

    device_values[i] is a dict {property name: value} applied to instrument i, for example
    {'Midi Channel': 2} (channels count from 0) or {'CV Scale 1': 85}.
    panel_height is the programmer panel height in units; by default one unit per row of knobs.
    """
    device_values = device_values or [{} for _ in device_names]
    root = iff.read_file(TEMPLATE)
    device_ids = device_ids or [FIRST_DEVICE_ID] + [FIRST_COPY_ID + i for i in range(len(device_names) - 1)]
    devl = root.find(b'CAT ', b'DEVL')[0]
    proto = devl.children[0]
    devl.children = []
    for dev_id, name, values in zip(device_ids, device_names, device_values):
        dev = proto.clone()
        parm = dev.find(b'PARM')[0]
        for prop, value in values.items():
            parm.data = set_device_value(parm.data, prop, value)
        dev.find(b'DESC')[0].data = device_desc(dev.find(b'DESC')[0].data, dev_id, name)
        devl.children.append(dev)
    top_desc = root.find(b'DESC')[0]
    suffix = top_desc.data[top_desc.data.index(u32(len('Combinator Of Devices')) + b'Combinator'):]
    top_desc.data = top_desc.data[:6] + text(patch_name) + suffix
    root.find(b'DCHL')[0].data = SECTION_1 + u32(len(device_ids)) + b''.join(u32(i) for i in device_ids)
    body = root.find(b'BODY')[0]
    body.data = build_body(body.data, device_ids, controls, panel_height or knob_row_count(controls))
    return root


# ---- reading a hand-edited combinator back ---------------------------------------------

def read_control_names(body):
    """Return {control id: name} from the 64-slot name table of a combinator body."""
    at = body.index(u32(CONTROL_SLOTS) + u32(1) + b'\x01') + 4
    names = {}
    for slot in range(1, CONTROL_SLOTS + 1):
        named = body[at + 4]
        length = struct.unpack('>I', body[at + 5:at + 9])[0]
        if named:
            names[slot] = body[at + 9:at + 9 + length].decode('ascii')
        at += 9 + length
    return names


def read_control_positions(body):
    """Return {control id: (x, y)} for every knob and switch on the panel layout."""
    _, _, items, _ = split_template_layout(body)
    positions = {}
    for piece in items.split(b'\x01' + u32(0) + u32(3))[:-1]:
        words = [struct.unpack('>I', piece[i:i + 4])[0] for i in range(0, len(piece), 4)]
        if words[:4] == [1, 2, 0, 1]:
            positions[words[4]] = (words[5], words[6])
        elif words[:3] == [0, 1, 1]:
            positions[words[3]] = (words[4], words[5])
    return positions


def read_panel(path):
    """Return {control id: (name, x, y)} from a combinator saved by Reason (or by this generator)."""
    body = iff.read_file(path).find(b'BODY')[0].data
    names = read_control_names(body)
    return {i: (names.get(i), x, y) for i, (x, y) in read_control_positions(body).items()}
