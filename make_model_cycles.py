"""Generate a combinator with a control for every CC a Model:Cycles track recognizes.

Each control is mapped straight to its CC on an External MIDI Instrument. The CCs are split
8 per instrument, and each instrument's soft knob n is set to the n-th CC of its group, so the
instrument's own CV Scale / Offset knobs can be automated as well.
One extra knob (Channel) drives the Midi Channel of every instrument.

CC numbers: Model:Cycles user manual, Appendix A (track, playback and LFO parameters).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cmb
import iff

# ---- settings ------------------------------------------------------------------------

TRACK_CHANNEL = 1                       # MIDI channel the instruments start on (1-16)
HAND_EDITED_FILE = 'Model Cycles.cmb'   # names and positions are read from here, never written
OUTPUT_FILE = 'Model Cycles (generated).cmb'
PATCH_NAME = 'Model Cycles'
SOFT_KNOBS_PER_INSTRUMENT = 8

# (control name, CC number) in the order the manual lists them
MODEL_CYCLES_CCS = [
    ('Note', 3), ('Mute', 94), ('Track Level', 95), ('Pan', 10),
    ('Pitch', 65), ('Decay Time', 80), ('Color', 16), ('Shape', 17),
    ('Sweep', 18), ('Contour', 19), ('Delay Send', 12), ('Reverb Send', 13),
    ('Volume + Dist', 7), ('Swing', 15), ('Chance', 14), ('Machine', 70),
    ('Punch', 66), ('Gate', 67),
    ('LFO Speed', 102), ('LFO Mult', 103), ('LFO Fade', 104), ('LFO Dest', 105),
    ('LFO Wave', 106), ('LFO Phase', 107), ('LFO Reset', 108), ('LFO Depth', 109),
]

# these become on/off switches, stacked in this order under the Channel knob
SWITCH_NAMES = ['Mute', 'Punch', 'Gate']

# panel positions: one row of knobs per instrument, the Channel knob and the switches at the left
FIRST_KNOB_X = 252
KNOB_SPACING_X = 56
CHANNEL_KNOB_X = 169
FIRST_ROW_Y = 59
ROW_SPACING_Y = 60


def soft_knob_property(n):
    """Name of the instrument property that holds the CC number of soft knob n."""
    return 'Soft Knob Destination Controller No' + ('' if n == 1 else ' %d' % n)


def groups_of_soft_knobs(ccs):
    return [ccs[i:i + SOFT_KNOBS_PER_INSTRUMENT]
            for i in range(0, len(ccs), SOFT_KNOBS_PER_INSTRUMENT)]


def cc_mapping(instrument, cc):
    """Mapping straight to the CC target of the given instrument."""
    return [cmb.Mapping(instrument, 'CC %d' % cc)]


def cc_knob(knob_id, instrument, cc, column, name):
    """A knob in the given column of the instrument's row, driving the CC directly."""
    x = FIRST_KNOB_X + KNOB_SPACING_X * column
    y = FIRST_ROW_Y + ROW_SPACING_Y * instrument
    return cmb.Control(knob_id, name, x, y, cc_mapping(instrument, cc))


def cc_switch(instrument, cc, name):
    """A switch in the column under the Channel knob, driving the CC directly."""
    position = SWITCH_NAMES.index(name)
    y = FIRST_ROW_Y + ROW_SPACING_Y * (position + 1)
    return cmb.Control(cmb.FIRST_SWITCH_ID + position, name, CHANNEL_KNOB_X, y,
                       cc_mapping(instrument, cc))


def channel_knob(knob_id, instrument_count):
    mappings = [cmb.Mapping(i, 'Midi Channel') for i in range(instrument_count)]
    return cmb.Control(knob_id, 'Channel', CHANNEL_KNOB_X, FIRST_ROW_Y, mappings)


def controls_for_instrument(instrument, group, first_knob_id):
    """Knobs fill the row left to right; switches go to their column. Returns (controls, soft knob CCs)."""
    controls, ccs = [], {}
    knob_id, column = first_knob_id, 0
    for slot, (name, cc) in enumerate(group):
        ccs[soft_knob_property(slot + 1)] = cc
        if name in SWITCH_NAMES:
            controls.append(cc_switch(instrument, cc, name))
        else:
            controls.append(cc_knob(knob_id, instrument, cc, column, name))
            knob_id += 1
            column += 1
    return controls, ccs


def build():
    groups = groups_of_soft_knobs(MODEL_CYCLES_CCS)
    controls = [channel_knob(1, len(groups))]
    device_values = []
    knob_id = 2
    for instrument, group in enumerate(groups):
        made, ccs = controls_for_instrument(instrument, group, knob_id)
        controls += made
        knob_id += sum(1 for c in made if c.id < cmb.FIRST_SWITCH_ID)
        device_values.append(dict(ccs, **{'Midi Channel': TRACK_CHANNEL - 1}))
    device_names = ['Model:Cycles CCs %d' % (i + 1) for i in range(len(groups))]
    apply_hand_edited_panel(controls)
    return cmb.build_combinator(PATCH_NAME, device_names, controls, None, device_values)


def apply_hand_edited_panel(controls):
    """Take each control's name and position from the hand-edited file, when it has that control."""
    path = os.path.join(HERE, HAND_EDITED_FILE)
    if not os.path.exists(path):
        return
    panel = cmb.read_panel(path)
    for c in controls:
        if c.id in panel:
            c.name, c.x, c.y = panel[c.id]


def main():
    out = os.path.join(HERE, OUTPUT_FILE)
    iff.write_file(out, build())
    print('wrote', out)


main()
