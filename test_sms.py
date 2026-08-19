from services.sms_service import SMSService

# create service instance
sms = SMSService()

# send test SMS
response = sms.client.messages.create(
    body=" HEY IDRISSE,Twilio test from Smart Attendance System",
    from_=sms.from_number,
    to="+917397331054"   # <-- your phone number
)

print("SMS SENT ✔")
print("SID:", response.sid)

# Test in Shell Command $ python manage.py shell
#from services.sms_service import SMSService; sms=SMSService(); sms.client.messages.create(body="Good morning mister Vinu, you are selected to be the next Indian Hero !!", from_=sms.from_number, to="+916374868940")