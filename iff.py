"""Read and write the chunked container used by Reason .cmb files.

A chunk is a 4-byte tag, a 4-byte big-endian length and the data, padded to an even size.
FORM and CAT chunks hold a 4-byte subtype followed by more chunks.
"""
import struct

CONTAINERS = (b'FORM', b'CAT ')


class Chunk:
    def __init__(self, tag, data=b'', subtype=None, children=None):
        self.tag = tag
        self.data = data
        self.subtype = subtype
        self.children = children if children is not None else []

    def is_container(self):
        return self.tag in CONTAINERS

    def find(self, tag, subtype=None):
        """Return the direct children with this tag (and subtype, for containers)."""
        return [c for c in self.children
                if c.tag == tag and (subtype is None or c.subtype == subtype)]

    def clone(self):
        return Chunk(self.tag, self.data, self.subtype, [c.clone() for c in self.children])


def parse_chunks(buf, pos, end):
    chunks = []
    while pos + 8 <= end:
        tag = buf[pos:pos + 4]
        size = struct.unpack('>I', buf[pos + 4:pos + 8])[0]
        if tag in CONTAINERS:
            kids = parse_chunks(buf, pos + 12, pos + 8 + size)
            chunks.append(Chunk(tag, subtype=buf[pos + 8:pos + 12], children=kids))
        else:
            chunks.append(Chunk(tag, buf[pos + 8:pos + 8 + size]))
        pos += 8 + size + (size & 1)
    return chunks


def read_file(path):
    buf = open(path, 'rb').read()
    return parse_chunks(buf, 0, len(buf))[0]


def serialize(chunk):
    if chunk.is_container():
        body = chunk.subtype + b''.join(serialize(c) for c in chunk.children)
    else:
        body = chunk.data
    pad = b'\x00' if len(body) & 1 else b''
    return chunk.tag + struct.pack('>I', len(body)) + body + pad


def write_file(path, chunk):
    open(path, 'wb').write(serialize(chunk))
