import base64, hashlib, hmac, json, re, time
from .mapper import event_object

# HubSpot's v3 URI decoding list, not blanket unquoting.
_DECODE={f'{ord(c):02x}':c for c in ":/?@!$'()*,;"}

def valid_signature(secret, method, uri, body, headers, allow_v1=False, now=None):
    sig=headers.get('x-hubspot-signature-v3')
    if sig is not None:
        stamp=headers.get('x-hubspot-request-timestamp','')
        try:
            if abs((time.time() if now is None else now)*1000-int(stamp))>300000: return False
        except (ValueError,OverflowError): return False
        uri=re.sub(r'%([0-9a-fA-F]{2})',lambda m:_DECODE.get(m.group(1).lower(),m.group(0)),uri)
        raw=method.encode()+uri.encode()+body+stamp.encode()
        expected=base64.b64encode(hmac.new(secret.encode(),raw,hashlib.sha256).digest()).decode()
        return hmac.compare_digest(expected,sig)
    version=headers.get('x-hubspot-signature-version','')
    sig=headers.get('x-hubspot-signature','')
    if version=='v1' and allow_v1 and sig:
        return hmac.compare_digest(hashlib.sha256(secret.encode()+body).hexdigest(),sig)
    return False

def job_for_event(event):
    obj=event_object(event)
    if not obj: return None
    # eventId alone is not guaranteed unique; attemptNumber changes on retry.
    stable={k:v for k,v in event.items() if k!='attemptNumber'}
    key=hashlib.sha256(json.dumps(stable,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return key,{'kind':obj[0],'remote_id':obj[1]}
