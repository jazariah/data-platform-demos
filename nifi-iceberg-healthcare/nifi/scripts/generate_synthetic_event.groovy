import org.apache.commons.io.IOUtils
import org.apache.nifi.processor.io.StreamCallback
import groovy.json.JsonOutput
import java.time.Instant
import java.time.format.DateTimeFormatter
import java.util.UUID

def flowFile = session.get()
if (!flowFile) return

def eventTypes = ['hl7_adt', 'fhir_patient', 'vitals', 'medication', 'alert']
def units = [
    [id: 'ER', name: 'Emergency Department'],
    [id: 'ICU', name: 'Intensive Care Unit'],
    [id: 'MS', name: 'Medical-Surgical'],
    [id: 'CARD', name: 'Cardiology'],
    [id: 'ONC', name: 'Oncology']
]
def firstNames = ['Alex', 'Jordan', 'Taylor', 'Morgan', 'Casey', 'Riley', 'Quinn', 'Avery']
def lastNames = ['Smith', 'Johnson', 'Williams', 'Brown', 'Davis', 'Miller', 'Wilson', 'Moore']
def meds = [
    [name: 'Lisinopril', route: 'PO', dose: '10mg'],
    [name: 'Metoprolol', route: 'PO', dose: '25mg'],
    [name: 'Heparin', route: 'IV', dose: '5000 units']
]
def alertTypes = ['vitals_threshold', 'medication_interaction', 'fall_risk', 'sepsis_screen', 'code_blue']

def rnd = new Random()
def eventType = eventTypes[rnd.nextInt(eventTypes.size())]
def unit = units[rnd.nextInt(units.size())]
def patientId = UUID.randomUUID().toString()
def encounterId = UUID.randomUUID().toString()
def eventId = UUID.randomUUID().toString()
def mrn = "MRN${String.format('%08d', rnd.nextInt(100000000))}"
def first = firstNames[rnd.nextInt(firstNames.size())]
def last = lastNames[rnd.nextInt(lastNames.size())]
def bed = "${unit.id}-${String.format('%02d', 1 + rnd.nextInt(20))}"
def ts = Instant.now().toString()
def payload = [:]
def rawHl7 = null

switch (eventType) {
    case 'hl7_adt':
        def msgType = ['A01', 'A02', 'A08'][rnd.nextInt(3)]
        payload = [
            message_type: "ADT^${msgType}",
            mrn: mrn,
            patient_name: "${last}, ${first}",
            unit_id: unit.id,
            unit_name: unit.name,
            bed: bed,
            encounter_id: encounterId,
            attending: "Dr. ${last}",
            status: 'admitted',
            acuity: 1 + rnd.nextInt(5)
        ]
        rawHl7 = "MSH|^~\\\\&|EPIC|MGH-001|NIFI|INGEST|${ts}||ADT^${msgType}|${eventId.take(12)}|P|2.5\\r" +
            "PID|1||${mrn}^^^MR||${last}^${first}||19900101|M\\r" +
            "PV1|1|I|${unit.id}^${bed}^^^${unit.name}||||${payload.attending}|||||||||${encounterId}"
        break
    case 'fhir_patient':
        payload = [
            resourceType: 'Patient',
            id: patientId,
            identifier: [[system: 'urn:oid:MGH-001:mrn', value: mrn]],
            name: [[family: last, given: [first]]],
            gender: 'unknown',
            birthDate: '1990-01-01',
            unit: unit.name,
            bed: bed
        ]
        break
    case 'vitals':
        def critical = rnd.nextDouble() < 0.12
        payload = [
            heart_rate_bpm: critical ? (40 + rnd.nextInt(100)) : (60 + rnd.nextInt(40)),
            spo2_pct: critical ? (82 + rnd.nextInt(8)) : (95 + rnd.nextInt(5)),
            systolic_bp: critical ? (150 + rnd.nextInt(50)) : (100 + rnd.nextInt(30)),
            diastolic_bp: 60 + rnd.nextInt(30),
            temperature_f: critical ? (100.5 + rnd.nextDouble() * 3) : (97.5 + rnd.nextDouble() * 2),
            respiratory_rate: 12 + rnd.nextInt(12),
            unit_id: unit.id,
            bed: bed,
            is_critical: critical,
            device_id: "MON-${unit.id}-${bed}"
        ]
        break
    case 'medication':
        def med = meds[rnd.nextInt(meds.size())]
        payload = [
            order_id: UUID.randomUUID().toString(),
            medication_name: med.name,
            route: med.route,
            dose: med.dose,
            action: ['ordered', 'administered', 'held'][rnd.nextInt(3)],
            ordered_by: "Dr. ${last}",
            unit_id: unit.id,
            bed: bed,
            pharmacy_verified: true,
            interaction_check_passed: rnd.nextDouble() > 0.05
        ]
        break
    case 'alert':
        def severity = ['info', 'warning', 'critical'][rnd.nextInt(3)]
        def at = alertTypes[rnd.nextInt(alertTypes.size())]
        payload = [
            alert_id: UUID.randomUUID().toString(),
            alert_type: at,
            severity: severity,
            message: "Clinical alert: ${at} for ${bed}",
            unit_id: unit.id,
            bed: bed,
            acknowledged: false,
            escalation_level: severity == 'critical' ? 2 : (severity == 'warning' ? 1 : 0),
            assigned_to: "RN ${unit.id}-Pool"
        ]
        break
}

def event = [
    event_id: eventId,
    event_type: eventType,
    timestamp: ts,
    hospital_id: 'MGH-001',
    patient_id: patientId,
    encounter_id: encounterId,
    payload: payload,
    raw_hl7: rawHl7
]

flowFile = session.write(flowFile, { out ->
    out.write(JsonOutput.toJson(event).getBytes('UTF-8'))
} as StreamCallback)

flowFile = session.putAttribute(flowFile, 'event_type', eventType)
flowFile = session.putAttribute(flowFile, 'mime.type', 'application/json')
if (payload.is_critical != null) {
    flowFile = session.putAttribute(flowFile, 'is_critical', payload.is_critical.toString())
}
if (payload.severity != null) {
    flowFile = session.putAttribute(flowFile, 'severity', payload.severity.toString())
}
session.transfer(flowFile, REL_SUCCESS)
