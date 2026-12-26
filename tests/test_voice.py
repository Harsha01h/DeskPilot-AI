import io
import shutil
import wave
import pytest
from deskpilot.voice import speak

@pytest.mark.skipif(not (shutil.which('espeak-ng') or shutil.which('espeak')),reason='Local TTS binary not installed')
def test_local_tts_generates_valid_wav(monkeypatch):
    monkeypatch.setenv('TTS_PROVIDER','local')
    audio,kind=speak('You have twelve annual leave days remaining.')
    assert kind=='audio/wav'
    with wave.open(io.BytesIO(audio),'rb') as f:
        frames=f.readframes(f.getnframes())
        assert f.getframerate()>0 and len(frames)==f.getnframes()*f.getsampwidth()*f.getnchannels()
        assert f.getnframes()/f.getframerate()>1
