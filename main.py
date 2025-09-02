import os
from fastapi import FastAPI, Form
from fastapi.responses import PlainTextResponse
from twilio.twiml.voice_response import VoiceResponse
from twilio.rest import Client
from dotenv import load_dotenv
import openai

load_dotenv()

app = FastAPI()

# Load env variables
TWILIO_SID = os.getenv("TWILIO_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_NUMBER = os.getenv("TWILIO_NUMBER")
MY_PHONE = os.getenv("MY_PHONE")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
PUBLIC_URL = os.getenv("PUBLIC_URL")  # Render URL, set in Render env

client = Client(TWILIO_SID, TWILIO_AUTH_TOKEN)
openai.api_key = OPENAI_API_KEY

@app.get("/")
def root():
    return {"status": "running"}

@app.post("/voice")
async def voice_handler(SpeechResult: str = Form(None)):
    """
    Handles incoming Twilio POSTs.
    - When Twilio posts SpeechResult (after a <Gather input="speech">), we call OpenAI and say the answer.
    - Then we re-prompt with a <Gather> so the caller can continue the conversation.
    """
    resp = VoiceResponse()

    if SpeechResult:
        # Call OpenAI ChatCompletion (adjust model name if you have others)
        try:
            completion = openai.ChatCompletion.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You are a doctor appointment booking agent. Ask date, time and confirm the booking."},
                    {"role": "user", "content": SpeechResult}
                ],
                max_tokens=300,
                temperature=0.2
            )
            answer = completion["choices"][0]["message"]["content"].strip()
        except Exception as e:
            answer = "Sorry, I had trouble contacting the assistant. Please try again later."
            print("OpenAI error:", e)

        resp.say(answer, voice="Polly.Joanna")
    else:
        # initial greeting
        resp.say("Hello! I am the clinic booking assistant.", voice="Polly.Joanna")

    # Always add a Gather so Twilio listens for the caller's next utterance.
    # Twilio will POST back to /voice with SpeechResult.
    gather = resp.gather(input="speech", speech_timeout="auto", action="/voice", method="POST")
    gather.say("How can I help you today? For example, you can say: I want to book an appointment.", voice="Polly.Joanna")

    return PlainTextResponse(str(resp), media_type="application/xml")

@app.post("/call")
async def make_call():
    """
    Trigger outbound call to MY_PHONE. Twilio will call and then hit /voice for TwiML.
    """
    call = client.calls.create(
        to=MY_PHONE,
        from_=TWILIO_NUMBER,
        url=f"{PUBLIC_URL}/voice"
    )
    return {"call_sid": call.sid}
