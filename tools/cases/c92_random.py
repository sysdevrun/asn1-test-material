"""Pseudo-random values for the composite schemas (fixed seeds: the output is reproducible).

Hand-written vectors look at one rule at a time; these mix many rules in one message, at arbitrary
bit offsets.  Their expected encodings come from the reference encoder alone, and are confirmed by
the reference decoder and by the independent tools listed in each vector's "verification".
"""
from refuper.dsl import REGISTRY
from refuper.gen import Gen

PLAN = [('AnnexA1', 'PersonnelRecord', 25), ('AnnexA2', 'PersonnelRecord', 25), ('AnnexA3', 'PersonnelRecord', 25),
        ('AnnexA4', 'Ax', 40), ('TransitTicket', 'Ticket', 60), ('SensorTelemetry', 'Report', 60),
        ('RadioControl', 'Message', 80), ('RoadAwareness', 'Awareness', 50), ('DirectoryEntry', 'Entry', 50),
        ('OpenTypeTable', 'InvokeExt', 15), ('SequenceExtensionGroups', None, 12), ('SequenceExtensible', None, 6),
        ('ChoiceExtensible', None, 6), ('SetExplicitTags', None, 6), ('SetExtensible', None, 10),
        ('SequenceOfStructured', None, 8), ('SequenceDefault', None, 8), ('SequenceOptional', None, 4)]

by_name = {m.name: m for m in REGISTRY}
for mod, type_name, count in PLAN:
    m = by_name[mod]
    names = [type_name] if type_name else [n for n in m.types if n not in m.hidden]
    for name in names:
        g = Gen(m, '%s.%s' % (mod, name))
        seen = {repr(v.value) for v in m.vectors if v.type_name == name and v.kind == 'roundtrip'}
        done = tries = 0
        while done < count and tries < count * 20:
            tries += 1
            v = g.value(m.types[name])
            key = repr(v)
            if key in seen:
                continue
            seen.add(key)
            m.vec(name, v, note='pseudo-random value', tags=['random'])
            done += 1
