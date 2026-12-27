"""Protocol-style schemas written for this corpus, combining many features in one message."""
from refuper.ir import *
from refuper.dsl import module, V

ALNUM = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'

# ----------------------------------------------------------------- ticketing
m = module('TransitTicket', '20-composite', 'A public-transport ticket (original schema)',
           doc='''In the style of barcode ticket formats: tight integer ranges, restricted alphabets,
           optional parts, an extensible CHOICE of products and a versioned extension group.''',
           tags=['composite', 'sequence', 'choice', 'extensible', 'permitted-alphabet'])
m.add('StopCode', Integer(1, 9999999))
m.add('Traveller', Sequence([
    F('category', Enumerated(['adult', 'child', 'senior', 'student', 'companion'], ext=['dog', 'bicycle'])),
    OPT('name', CharString('UTF8String')),
    OPT('birthYear', Integer(1900, 2155)),
    DEF('count', Integer(1, 64), 1)]))
m.add('Journey', Sequence([
    F('origin', Ref('StopCode')), F('destination', Ref('StopCode')),
    OPT('via', SequenceOf(Ref('StopCode'), 1, 4)),
    DEF('travelClass', Enumerated(['first', 'second']), 'second'),
    DEF('returnIncluded', Boolean(), False)]))
m.add('Pass', Sequence([
    F('zones', SequenceOf(Integer(1, 255), 1, 8)),
    F('period', Enumerated(['day', 'week', 'month', 'year'], ext=['weekend'])),
    OPT('activations', Integer(0, 31))], ext=[]))
m.add('Product', Choice([F('journey', Ref('Journey')), F('pass', Ref('Pass')), F('carnet', Integer(2, 20))],
                        ext=[F('reservation', Sequence([F('train', CharString('IA5String', 1, 8, alphabet=ALNUM)),
                                                         F('coach', Integer(1, 99)), F('seat', Integer(1, 999))])),
                             F('voucher', OctetString(4, 16))]))
m.add('Ticket', Sequence([
    F('version', Integer(1, 15)),
    F('issuer', CharString('IA5String', 2, 4, alphabet=ALNUM)),
    F('serial', Integer(0, None)),
    F('issuedOn', Integer(0, 36524)),
    F('validFrom', Integer(0, 1439)),
    DEF('validMinutes', Integer(1, 527040), 120),
    F('product', Ref('Product')),
    F('travellers', SequenceOf(Ref('Traveller'), 1, 8)),
    OPT('priceCents', Integer(0, 9999999)),
    DEF('currency', CharString('IA5String', 3, 3, alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ'), 'EUR'),
    F('conditions', BitString(4, 4)),
    OPT('signature', OctetString(32, 72)),
], ext=[Group([OPT('note', CharString('UTF8String')), OPT('loyaltyCard', CharString('NumericString', 8, 16))], version=2),
        OPT('carbonGrams', Integer(0, 1000000))]))
SIG = bytes((i * 37 + 11) & 0xFF for i in range(64))
m.vec('Ticket', {'version': 1, 'issuer': 'SNC', 'serial': 0, 'issuedOn': 0, 'validFrom': 0,
                 'product': {'carnet': 10}, 'travellers': [{'category': 'adult'}], 'conditions': '0000'},
      note='smallest ticket: defaults everywhere')
m.vec('Ticket', {'version': 2, 'issuer': 'RATP', 'serial': 123456789, 'issuedOn': 9125, 'validFrom': 510,
                 'validMinutes': 90,
                 'product': {'journey': {'origin': 8727100, 'destination': 8775800, 'via': [8739300],
                                         'travelClass': 'first', 'returnIncluded': True}},
                 'travellers': [{'category': 'adult', 'name': 'Zo\u00e9 Martin', 'birthYear': 1987},
                                {'category': 'child', 'count': 2}],
                 'priceCents': 15490, 'currency': 'EUR', 'conditions': '1010', 'signature': SIG},
      note='single journey for three travellers, signed', tags=['non-ascii'])
m.vec('Ticket', {'version': 3, 'issuer': 'DB', 'serial': 2 ** 40, 'issuedOn': 36524, 'validFrom': 1439,
                 'validMinutes': 527040,
                 'product': {'pass': {'zones': [1, 2, 3, 255], 'period': 'weekend', 'activations': 31}},
                 'travellers': [{'category': 'bicycle'}, {'category': 'senior', 'birthYear': 1950}],
                 'currency': 'CHF', 'conditions': '1111',
                 'note': 'G\u00fcltig am Wochenende', 'loyaltyCard': '70814400123456', 'carbonGrams': 2300},
      note='extension values everywhere: enumerations, group, later addition', tags=['non-ascii'])
m.vec('Ticket', {'version': 15, 'issuer': 'A1', 'serial': 255, 'issuedOn': 20000, 'validFrom': 0,
                 'product': {'reservation': {'train': 'TGV6601', 'coach': 12, 'seat': 87}},
                 'travellers': [{'category': 'student', 'count': 64}] * 8, 'priceCents': 0, 'conditions': '0001',
                 'loyaltyCard': '12345678'},
      note='extension alternative of the product CHOICE; eight travellers')
m.vec('Ticket', {'version': 4, 'issuer': 'ZZ9', 'serial': 1, 'issuedOn': 1, 'validFrom': 1,
                 'product': {'voucher': bytes(range(16))}, 'travellers': [{'category': 'dog'}],
                 'conditions': '0100', 'carbonGrams': 0},
      note='only the second extension addition is present')

# ----------------------------------------------------------------- telemetry
m = module('SensorTelemetry', '20-composite', 'A sensor telemetry report (original schema)',
           doc='Fixed-size identifiers, signed ranges, nested lists, DEFAULT values and an extensible CHOICE.',
           tags=['composite', 'sequence', 'sequence-of', 'choice', 'default'])
m.add('Position', Sequence([F('latitude', Integer(-900000000, 900000000)), F('longitude', Integer(-1800000000, 1800000000)),
                            OPT('altitudeDm', Integer(-10000, 90000))]))
m.add('Measurement', Choice([F('temperature', Integer(-400, 850)), F('humidity', Integer(0, 1000)),
                             F('pressure', Integer(30000, 110000)), F('raw', OctetString(1, 8)), F('alarm', Boolean())],
                            ext=[F('acceleration', Sequence([F('x', Integer(-2048, 2047)), F('y', Integer(-2048, 2047)),
                                                             F('z', Integer(-2048, 2047))])),
                                 F('ratio', Real())]))
m.add('Reading', Sequence([F('channel', Integer(0, 15)), F('value', Ref('Measurement')),
                           DEF('quality', Enumerated(['good', 'suspect', 'bad']), 'good'),
                           OPT('ageSeconds', Integer(0, None))]))
m.add('Report', Sequence([
    F('device', OctetString(6, 6)), F('counter', Integer(0, 65535)), F('uptime', Integer(0, 4294967295)),
    F('status', BitString(8, 8)), F('readings', SequenceOf(Ref('Reading'), 0, 32)),
    OPT('position', Ref('Position')), DEF('firmware', CharString('IA5String', 1, 12), '1.0'),
    OPT('battery', Integer(0, 100))], ext=[OPT('neighbours', SequenceOf(OctetString(6, 6), 0, 16))]))
DEV = bytes.fromhex('02A1B2C3D4E5')
m.vec('Report', {'device': DEV, 'counter': 0, 'uptime': 0, 'status': '00000000', 'readings': []},
      note='empty report')
m.vec('Report', {'device': DEV, 'counter': 4242, 'uptime': 86400, 'status': '10000001',
                 'readings': [{'channel': 0, 'value': {'temperature': 215}},
                              {'channel': 1, 'value': {'humidity': 487}, 'quality': 'suspect'},
                              {'channel': 2, 'value': {'pressure': 101325}, 'ageSeconds': 3},
                              {'channel': 15, 'value': {'alarm': True}, 'quality': 'bad', 'ageSeconds': 100000}],
                 'position': {'latitude': 488566140, 'longitude': 23522219, 'altitudeDm': 350},
                 'firmware': '2.7.1', 'battery': 93},
      note='typical report')
m.vec('Report', {'device': bytes(6), 'counter': 65535, 'uptime': 4294967295, 'status': '11111111',
                 'readings': [{'channel': 3, 'value': {'acceleration': {'x': -2048, 'y': 2047, 'z': 0}}},
                              {'channel': 4, 'value': {'ratio': 0.5}},
                              {'channel': 5, 'value': {'raw': b'\x00\x01\x02\x03\x04\x05\x06\x07'}},
                              {'channel': 6, 'value': {'temperature': -400}}],
                 'position': {'latitude': -900000000, 'longitude': 1800000000},
                 'neighbours': [bytes([i] * 6) for i in range(3)]},
      note='extension alternatives, extreme values and the extension addition', tags=['real'])
m.vec('Report', {'device': DEV, 'counter': 1, 'uptime': 1, 'status': '01010101',
                 'readings': [{'channel': i % 16, 'value': {'humidity': i * 31}} for i in range(32)]},
      note='32 readings: the largest list')

# ------------------------------------------------------------- radio control
m = module('RadioControl', '20-composite', 'A layer-3 signalling message set (original schema)',
           doc='''In the style of cellular radio resource control protocols: nested CHOICEs with spare
           alternatives, many small ENUMERATEDs, fixed-size BIT STRINGs, critical extensions and
           non-critical extension groups.''',
           tags=['composite', 'choice', 'sequence', 'extensible', 'extension-group', 'enumerated'])
m.add('CellId', BitString(28, 28))
m.add('Band', Integer(1, 256))
m.add('Capability', Sequence([F('bands', SequenceOf(Ref('Band'), 1, 16)),
                              F('category', Enumerated(['c1', 'c2', 'c3', 'c4', 'spare4', 'spare3', 'spare2', 'spare1'])),
                              OPT('features', BitString(16, 16))],
                             ext=[Group([OPT('mimoLayers', Enumerated(['two', 'four', 'eight'])),
                                         OPT('carrierAggregation', Null())]),
                                  Group([OPT('powerClass', Integer(1, 4))])]))
m.add('Setup', Sequence([F('transactionId', Integer(0, 3)),
                         F('criticalExtensions', Choice([
                             F('c1', Choice([F('r1', Sequence([F('cell', Ref('CellId')), F('timer', Enumerated(
                                 ['ms100', 'ms200', 'ms400', 'ms1000'])), OPT('priority', Integer(0, 7))],
                                 ext=[Group([OPT('redirectBand', Ref('Band'))])])),
                                             F('spare3', Null()), F('spare2', Null()), F('spare1', Null())])),
                             F('future', Sequence([]))]))]))
m.add('Reconfiguration', Sequence([F('transactionId', Integer(0, 3)),
                                   OPT('measurement', Sequence([F('period', Enumerated(['short', 'long'])),
                                                                F('threshold', Integer(-140, -44))])),
                                   OPT('addCells', SequenceOf(Ref('CellId'), 1, 4)),
                                   OPT('releaseCells', SequenceOf(Integer(0, 31), 1, 4)),
                                   OPT('securityKey', OctetString(16, 16))],
                                  ext=[OPT('lateExtension', OctetString())]))
m.add('Release', Sequence([F('cause', Enumerated(['normal', 'overload', 'failure', 'other'], ext=['maintenance'])),
                           OPT('waitTime', Integer(1, 16))]))
m.add('Message', Sequence([F('message', Choice([
    F('c1', Choice([F('setup', Ref('Setup')), F('reconfiguration', Ref('Reconfiguration')),
                    F('release', Ref('Release')), F('capability', Ref('Capability'))])),
    F('messageClassExtension', Sequence([]))]))]))
m.vec('Message', {'message': {'c1': {'release': {'cause': 'normal'}}}}, note='shortest message')
m.vec('Message', {'message': {'c1': {'release': {'cause': 'maintenance', 'waitTime': 16}}}},
      note='extension enumeration')
m.vec('Message', {'message': {'c1': {'setup': {'transactionId': 2, 'criticalExtensions': {'c1': {'r1': {
    'cell': '1010101010101010101010101010', 'timer': 'ms400', 'priority': 7}}}}}}}, note='setup, release 1 format')
m.vec('Message', {'message': {'c1': {'setup': {'transactionId': 3, 'criticalExtensions': {'c1': {'r1': {
    'cell': '0000000000000000000000000001', 'timer': 'ms100', 'redirectBand': 256}}}}}}},
      note='setup with a non-critical extension group')
m.vec('Message', {'message': {'c1': {'setup': {'transactionId': 0, 'criticalExtensions': {'future': {}}}}}},
      note='critical extension placeholder: an empty SEQUENCE')
m.vec('Message', {'message': {'c1': {'reconfiguration': {
    'transactionId': 1, 'measurement': {'period': 'long', 'threshold': -97},
    'addCells': ['1111000011110000111100001111', '0000111100001111000011110000'],
    'releaseCells': [0, 31], 'securityKey': bytes(range(16)), 'lateExtension': b'\xde\xad\xbe\xef'}}}},
      note='every optional part present')
m.vec('Message', {'message': {'c1': {'reconfiguration': {'transactionId': 0}}}}, note='nothing optional present')
m.vec('Message', {'message': {'c1': {'capability': {'bands': [1, 3, 7, 20, 256], 'category': 'c4',
                                                    'features': '1000000000000001', 'mimoLayers': 'four',
                                                    'carrierAggregation': None, 'powerClass': 3}}}},
      note='two extension groups present')
m.vec('Message', {'message': {'c1': {'capability': {'bands': [28], 'category': 'spare1', 'powerClass': 1}}}},
      note='only the second extension group present')
m.vec('Message', {'message': {'messageClassExtension': {}}}, note='outer CHOICE, second alternative')

# ------------------------------------------------------------ road awareness
m = module('RoadAwareness', '20-composite', 'A cooperative awareness message (original schema)',
           doc='''In the style of vehicle-to-everything messages: a fixed header, large geographic integer
           ranges, confidence fields, named-bit BIT STRINGs of fixed size and a bounded path history.''',
           tags=['composite', 'sequence', 'choice', 'named-bits', 'sequence-of'])
m.add('Header', Sequence([F('protocolVersion', Integer(0, 255)), F('messageId', Integer(0, 255)),
                          F('stationId', Integer(0, 4294967295))]))
m.add('Position', Sequence([F('latitude', Integer(-900000000, 900000001)),
                            F('longitude', Integer(-1800000000, 1800000001)),
                            F('confidence', Sequence([F('semiMajor', Integer(0, 4095)), F('semiMinor', Integer(0, 4095)),
                                                      F('orientation', Integer(0, 3601))])),
                            F('altitude', Sequence([F('value', Integer(-100000, 800001)),
                                                    F('confidence', Enumerated(['alt-000-01', 'alt-000-02', 'alt-000-05',
                                                                                 'alt-000-10', 'alt-000-20', 'alt-000-50',
                                                                                 'alt-001-00', 'alt-002-00', 'alt-005-00',
                                                                                 'alt-010-00', 'alt-020-00', 'alt-050-00',
                                                                                 'alt-100-00', 'alt-200-00', 'outOfRange',
                                                                                 'unavailable']))]))]))
m.add('Lights', BitString(8, 8, named=[('lowBeam', 0), ('highBeam', 1), ('leftTurn', 2), ('rightTurn', 3),
                                       ('daytime', 4), ('reverse', 5), ('fog', 6), ('parking', 7)]))
m.add('Vehicle', Sequence([
    F('heading', Integer(0, 3601)), F('speed', Integer(0, 16383)),
    F('direction', Enumerated(['forward', 'backward', 'unavailable'])),
    F('length', Integer(1, 1023)), F('width', Integer(1, 62)),
    F('acceleration', Integer(-160, 161)), F('curvature', Integer(-1023, 1023)),
    F('yawRate', Integer(-32766, 32767)),
    OPT('control', BitString(7, 7, named=[('brake', 0), ('gas', 1), ('emergencyBrake', 2), ('collisionWarning', 3),
                                          ('acc', 4), ('cruiseControl', 5), ('speedLimiter', 6)])),
    OPT('lanePosition', Integer(-1, 14)), OPT('lights', Ref('Lights'))], ext=[]))
m.add('PathPoint', Sequence([F('deltaLatitude', Integer(-131071, 131072)), F('deltaLongitude', Integer(-131071, 131072)),
                             F('deltaAltitude', Integer(-12700, 12800)), OPT('deltaTime', Integer(1, 65535))]))
m.add('Awareness', Sequence([
    F('header', Ref('Header')), F('generationDeltaTime', Integer(0, 65535)),
    F('stationType', Integer(0, 255)), F('position', Ref('Position')),
    F('dynamics', Choice([F('vehicle', Ref('Vehicle')), F('roadside', Sequence([OPT('zoneRadius', Integer(0, 255))],
                                                                              ext=[]))], ext=[])),
    OPT('pathHistory', SequenceOf(Ref('PathPoint'), 0, 40))], ext=[]))
POS = {'latitude': 488566140, 'longitude': 23522219,
       'confidence': {'semiMajor': 120, 'semiMinor': 80, 'orientation': 900},
       'altitude': {'value': 3500, 'confidence': 'alt-001-00'}}
VEH = {'heading': 1800, 'speed': 1389, 'direction': 'forward', 'length': 45, 'width': 18, 'acceleration': -12,
       'curvature': 0, 'yawRate': 0}
m.vec('Awareness', {'header': {'protocolVersion': 2, 'messageId': 2, 'stationId': 3735928559},
                    'generationDeltaTime': 12345, 'stationType': 5, 'position': POS, 'dynamics': {'vehicle': VEH}},
      note='moving car, no optional part')
m.vec('Awareness', {'header': {'protocolVersion': 2, 'messageId': 2, 'stationId': 1},
                    'generationDeltaTime': 65535, 'stationType': 5, 'position': POS,
                    'dynamics': {'vehicle': dict(VEH, control='1000100', lanePosition=-1, lights='10001000')},
                    'pathHistory': [{'deltaLatitude': -150, 'deltaLongitude': 320, 'deltaAltitude': 0, 'deltaTime': 100},
                                    {'deltaLatitude': -310, 'deltaLongitude': 660, 'deltaAltitude': -10},
                                    {'deltaLatitude': 131072, 'deltaLongitude': -131071, 'deltaAltitude': 12800,
                                     'deltaTime': 65535}]},
      note='optional vehicle data and a path history')
m.vec('Awareness', {'header': {'protocolVersion': 255, 'messageId': 255, 'stationId': 4294967295},
                    'generationDeltaTime': 0, 'stationType': 15,
                    'position': {'latitude': 900000001, 'longitude': 1800000001,
                                 'confidence': {'semiMajor': 4095, 'semiMinor': 4095, 'orientation': 3601},
                                 'altitude': {'value': 800001, 'confidence': 'unavailable'}},
                    'dynamics': {'roadside': {'zoneRadius': 200}}, 'pathHistory': []},
      note='roadside unit; every "unavailable" value')
m.vec('Awareness', {'header': {'protocolVersion': 0, 'messageId': 0, 'stationId': 0},
                    'generationDeltaTime': 1, 'stationType': 0,
                    'position': {'latitude': -900000000, 'longitude': -1800000000,
                                 'confidence': {'semiMajor': 0, 'semiMinor': 0, 'orientation': 0},
                                 'altitude': {'value': -100000, 'confidence': 'alt-000-01'}},
                    'dynamics': {'roadside': {}},
                    'pathHistory': [{'deltaLatitude': i * 100 - 2000, 'deltaLongitude': 2000 - i * 100,
                                     'deltaAltitude': i - 20} for i in range(40)]},
      note='minimum values and the longest path history')

# ------------------------------------------------------------------ directory
m = module('DirectoryEntry', '20-composite', 'A directory entry (original schema, EXPLICIT TAGS)',
           doc='''A SET with manual tags of several classes, so that the canonical order differs from the
           textual order, with one string type of each family, an OBJECT IDENTIFIER, a REAL and times.''',
           tagging='EXPLICIT', tags=['composite', 'set', 'tag-order', 'charstring'])
m.add('Entry', Set([
    F('commonName', CharString('UTF8String'), tag='[5]'),
    F('uid', CharString('PrintableString', 1, 16), tag='[APPLICATION 3]'),
    F('telephone', CharString('NumericString', 4, 15), tag='[2]'),
    OPT('initials', CharString('BMPString', 1, 4), tag='[9]'),
    F('objectClass', ObjectIdentifier()),
    F('active', Boolean()),
    OPT('score', Real(), tag='[PRIVATE 1]'),
    F('created', CharString('GeneralizedTime'), tag='[1]'),
    DEF('quotaMb', Integer(0, 1048575), 1024, tag='[0]'),
    F('roles', SetOf(Enumerated(['user', 'operator', 'admin'], ext=['auditor']), 0, 4), tag='[7]'),
    OPT('photo', OctetString(), tag='[APPLICATION 1]'),
], ext=[OPT('mail', CharString('IA5String', 3, 64), tag='[20]')]))
m.vec('Entry', {'commonName': 'Ana\u00efs Dupont', 'uid': 'adupont', 'telephone': '0123456789',
                'objectClass': '2.5.6.6', 'active': True, 'created': '20240229120000Z', 'roles': ['user']},
      note='canonical order: active, objectClass, [APPLICATION 1] photo, [APPLICATION 3] uid, [0] quotaMb, '
           '[1] created, [2] telephone, [5] commonName, [7] roles, [9] initials, [PRIVATE 1] score',
      tags=['non-ascii'])
m.vec('Entry', {'commonName': 'root', 'uid': 'root', 'telephone': '0000', 'initials': 'R',
                'objectClass': '1.3.6.1.4.1.1466.344', 'active': False, 'score': 0.75,
                'created': '19700101000000Z', 'quotaMb': 0, 'roles': ['admin', 'auditor', 'operator', 'user'],
                'photo': bytes(range(40)), 'mail': 'root@example.org'},
      note='every component present')
m.vec('Entry', {'commonName': '', 'uid': 'x', 'telephone': '999999999999999', 'objectClass': '2.5.6.7',
                'active': True, 'created': '20991231235959Z', 'quotaMb': 1048575, 'roles': []},
      note='boundary values')
