import org.apache.commons.io.IOUtils
import org.apache.nifi.processor.io.StreamCallback
import groovy.json.JsonSlurper
import groovy.json.JsonOutput
import java.security.MessageDigest

def flowFile = session.get()
if (!flowFile) return

def slurper = new JsonSlurper()
def text = flowFile.read().getText('UTF-8')
def event = slurper.parseText(text)

def hashValue = { String value ->
    if (!value) return value
    def digest = MessageDigest.getInstance('SHA-256')
    def hex = digest.digest(value.toString().getBytes('UTF-8')).collect { String.format('%02x', it) }.join()
    return "HASH_${hex.take(12)}"
}

def maskName = { String name ->
    if (!name) return name
    return 'REDACTED'
}

if (event.payload) {
    if (event.payload.mrn) {
        event.payload.mrn_original_present = true
        event.payload.mrn = hashValue(event.payload.mrn.toString())
    }
    if (event.payload.patient_name) {
        event.payload.patient_name = maskName(event.payload.patient_name.toString())
    }
    if (event.payload.ordered_by) {
        event.payload.ordered_by = maskName(event.payload.ordered_by.toString())
    }
    if (event.payload.attending) {
        event.payload.attending = maskName(event.payload.attending.toString())
    }
}

if (event.raw_hl7) {
    event.raw_hl7 = event.raw_hl7.toString()
        .replaceAll(/PID\\|1\\|\\|[^|]+/, 'PID|1||REDACTED_MRN')
        .replaceAll(/\\^[^\\|]+\\^[^\\r]+/, '^REDACTED^REDACTED')
}

if (event.payload?.identifier) {
    event.payload.identifier.each { id ->
        if (id.value) id.value = hashValue(id.value.toString())
    }
}
if (event.payload?.name) {
    event.payload.name.each { n ->
        n.family = maskName(n.family?.toString())
        if (n.given) n.given = n.given.collect { maskName(it.toString()) }
    }
}

event.pii_obfuscated = true
event.obfuscated_at = java.time.Instant.now().toString()
event.ingested_at = java.time.Instant.now().toString()

flowFile = session.write(flowFile, { out ->
    out.write(JsonOutput.toJson(event).getBytes('UTF-8'))
} as StreamCallback)

flowFile = session.putAttribute(flowFile, 'pii_obfuscated', 'true')
session.transfer(flowFile, REL_SUCCESS)
