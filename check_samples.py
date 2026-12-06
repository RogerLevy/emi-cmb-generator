"""Rebuild the sample files saved by Reason and compare them byte for byte."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import iff, cmb

SAMPLE_PANEL_HEIGHT = 2     # the samples were saved with the default 2-unit panel
SAMPLES = os.path.dirname(os.path.abspath(__file__))


def default_controls():
    return ([cmb.Control(i, 'Control %d' % i, 169 + 83 * i, 59) for i in range(1, 5)]
            + [cmb.Control(32 + i, 'Switch %d' % i, 169 + 83 * i, 104) for i in range(1, 5)])


def two_knobs(second_device_target):
    k1 = cmb.Control(5, 'MY KNOB 1', 167, 79, [cmb.Mapping(0, 'Midi Channel')])
    k2 = cmb.Control(6, 'MY KNOB 2', 592, 75, [cmb.Mapping(0, 'CC 25')])
    return k1, k2


def check(file_name, patch_name, device_names, controls, device_ids=None, device_values=None):
    built = iff.serialize(cmb.build_combinator(patch_name, device_names, controls, device_ids, device_values,
                                                  SAMPLE_PANEL_HEIGHT))
    want = open(os.path.join(SAMPLES, file_name), 'rb').read()
    print('PASS' if built == want else 'FAIL', file_name, len(built), len(want))
    if built != want:
        n = next((i for i in range(min(len(built), len(want))) if built[i] != want[i]), None)
        print('  first difference at byte', n)


def main():
    check('one emi.cmb', 'Init Patch', ['MIDI Out 1'], default_controls())
    check('four emis.cmb', 'one emi', ['MIDI Out 1', 'MIDI Out 1 copy', 'MIDI Out 1 copy 2', 'MIDI Out 1 copy 3'],
          default_controls(), [4, 7, 8, 9])
    k1, k2 = two_knobs('CC 25')
    check('one emi with two new knobs.cmb', 'four emis with new knob', ['MIDI Out 1'],
          default_controls() + [k1, k2])
    k1.mappings.append(cmb.Mapping(1, 'Midi Channel'))
    k2.mappings.append(cmb.Mapping(1, 'CV Scale 1'))
    check('two emis with two new knobs.cmb', 'two emis with two new knobs', ['MIDI Out 1', 'MIDI Out 1 copy'],
          default_controls() + [k1, k2], [4, 10], [{'CV Scale 1': 85}, {'CV Scale 1': 85}])

main()
