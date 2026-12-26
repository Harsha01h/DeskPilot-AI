"""Small live diagnostic. Never prints credentials or raw provider error text."""
from deskpilot.llm import GeminiModel
from deskpilot.mcp_client import MCPClient
from deskpilot.voice import speak, transcribe
from deskpilot.rag import PolicyStore

def main():
    model=GeminiModel()
    def route():
        assert model.route('What is the company VPN access policy?')=='policy'
    def vector():
        result=PolicyStore(model).search('How do I reset my company password?')
        assert any(p['id']=='IT-01' for p in result)
    def mcp():
        assert MCPClient().call('get_leave_balance')['remaining']==12
    def tts():
        audio,kind=speak('DeskPilot is ready.')
        assert len(audio)>100 and kind=='audio/wav'
    def stt():
        audio, _ = speak('How many leave days do I have left?')
        transcript = transcribe(audio).lower()
        assert 'leave' in transcript and 'days' in transcript
    errors=0
    for name,fn in [('LLM structured routing',route),('Embeddings and Chroma',vector),('MCP and PostgreSQL',mcp),('TTS generation',tts),('STT synthetic audio',stt)]:
        try:
            fn(); print(f'PASS: {name}')
        except Exception as exc:
            errors+=1
            print(f'FAIL: {name} ({type(exc).__name__}; status={getattr(exc, "status_code", None)}; code={getattr(exc, "code", None)})')
    print('Microphone/STT must still be tested in the browser.')
    return 1 if errors else 0

if __name__=='__main__':
    raise SystemExit(main())
