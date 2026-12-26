"""DeskPilot's presentation layer. All requests go through the same helpdesk graph."""
import hashlib
import os
from pathlib import Path
import uuid

import streamlit as st

from deskpilot.config import DEMO_EMPLOYEE
from deskpilot.graph import build_helpdesk
from deskpilot.security import normalize, redact
from deskpilot.voice import transcribe, speak_with_engine
from deskpilot.mcp_client import MCPClient
from deskpilot.tickets import list_recent
from deskpilot.gemini_api import GeminiError


ROOT = Path(__file__).resolve().parent
SUGGESTIONS = (
    ('Leave balance', f'How many leave days does {DEMO_EMPLOYEE} have left?'),
    ('Annual leave policy', 'How many annual leave days do employees receive?'),
    ('Reset password', 'How do I reset my company password?'),
    ('Work from home', 'Can I work from home?'),
)
ROUTE_LABELS = {
    'policy': 'POLICY LOOKUP',
    'leave_balance': 'EMPLOYEE RECORD',
    'department': 'EMPLOYEE RECORD',
    'ticket': 'SUPPORT TICKET',
    'blocked': 'REQUEST BLOCKED',
    'pii': 'PRIVACY REFUSAL',
    'injection': 'REQUEST BLOCKED',
    'out_of_scope': 'OUT OF SCOPE',
    'unknown': 'UNRESOLVED REQUEST',
    'error': 'SERVICE UNAVAILABLE',
}

st.set_page_config(page_title='DeskPilot AI', page_icon=':material/support_agent:', layout='wide',
                   initial_sidebar_state='expanded')


@st.cache_resource
def get_agent():
    return build_helpdesk()


def init_state():
    defaults = {'history': [], 'pending': None, 'last_audio': None,
                'audio_epoch': 0, 'autoplay_index': None, 'ticket_rows': None}
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def clear_conversation():
    st.session_state.history = []
    st.session_state.pending = None
    st.session_state.last_audio = None
    st.session_state.autoplay_index = None
    st.session_state.audio_epoch += 1


def sidebar():
    with st.sidebar:
        st.markdown('''<div class="dp-brand"><span class="dp-mark">dp.</span>
            <div><div class="dp-brand-name">DeskPilot<span> AI</span></div>
            <div class="dp-brand-sub">WORKPLACE SUPPORT</div></div></div>''', unsafe_allow_html=True)
        st.markdown('<div class="dp-side-label">01 / WORKSPACE</div>', unsafe_allow_html=True)
        with st.container(border=True):
            st.caption('DEMO EMPLOYEE')
            st.subheader(DEMO_EMPLOYEE)
            st.caption('Fixed demo identity · synthetic records')
        page = st.radio('Workspace view', ['Assistant', 'Support tickets'], key='workspace_view')
        st.markdown('<div class="dp-side-label">02 / CAPABILITIES</div>', unsafe_allow_html=True)
        st.markdown('**Policy search**  \nHR and IT knowledge base')
        st.markdown('**Employee self-service**  \nLeave balance and department')
        st.markdown('**Support requests**  \nConfirmed mock tickets')
        st.markdown('**Voice assistance**  \nRecord and hear answers')
        st.markdown('<div class="dp-side-label">03 / SESSION</div>', unsafe_allow_html=True)
        st.button('Clear conversation', key='clear_conversation', on_click=clear_conversation,
                  use_container_width=True)
        st.divider()
        st.caption('Local prototype, not a real employee login. Clearing the conversation does not delete submitted tickets.')
        st.caption('Voice recordings are sent to Gemini. Use synthetic information only; do not speak passwords or personal data.')
    return page


def handle(agent, question, voice=False, confirmed=False, request_id=None):
    with st.spinner('Checking your request…'):
        result = agent.ask(question, confirmed=confirmed, request_id=request_id)
        # The graph supplies the final validated answer. Never store raw audio or
        # raw transcripts in conversation history, and never render user HTML.
        display = (redact(normalize(question))[:1000]
                   if result['route'] != 'error' else 'Helpdesk request')
        if not confirmed:
            st.session_state.history.append({'role': 'user', 'text': display,
                                             'mode': 'VOICE' if voice else 'TEXT'})
        item = {'role': 'assistant', 'text': result['answer'], 'sources': result['sources'],
                'trace': result['trace'], 'route': result['route'],
                'execution': result.get('execution', []), 'latency_ms': result.get('latency_ms')}
        if voice:
            try:
                item['audio'], item['format'], item['engine'] = speak_with_engine(result['answer'])
            except Exception:
                item['voice_error'] = True
        st.session_state.history.append(item)
        if 'mcp:create_ticket' in item['trace']:
            st.session_state.ticket_rows = None
        if item.get('audio'):
            st.session_state.autoplay_index = len(st.session_state.history) - 1
        st.session_state.pending = (
            {'question': result['question'], 'request_id': str(uuid.uuid4()), 'voice': voice}
            if result.get('needs_confirmation') else None
        )


def render_inspector(item):
    with st.expander('Execution inspector'):
        st.caption('Actual graph timings · excludes speech transcription and synthesis')
        a, b, c = st.columns(3)
        latency = item.get('latency_ms')
        a.metric('Graph latency', f'{latency / 1000:.2f} s' if latency is not None else 'N/A')
        b.metric('Completed MCP calls', sum(t.startswith('mcp:') for t in item['trace']))
        c.metric('Route', item['route'].replace('_', ' '))
        for event in item.get('execution', []):
            left, right = st.columns([4, 1])
            left.text(event['node'] + (' / ' + event['decision'] if 'decision' in event else ''))
            right.text(f"{event['ms']:.2f} ms")
        if item['route'] == 'error':
            st.caption('Request failed safely. Partial node details are not retained.')
        st.caption('Execution trace')
        for j, step in enumerate(item['trace'], 1):
            st.code(f'{j:02d}  {step}', language=None)


def render_tickets():
    st.markdown('<div class="dp-masthead"><span>WORKSPACE / SUPPORT TICKETS</span><span class="dp-demo">LOCAL DEMO</span></div>', unsafe_allow_html=True)
    st.title('Support tickets.')
    st.caption('Read-only · authorized demo employee E102 · latest 50 records via MCP')
    if st.button('Refresh tickets', type='primary') or st.session_state.ticket_rows is None:
        try:
            with st.spinner('Retrieving tickets through MCP…'):
                st.session_state.ticket_rows = list_recent(MCPClient())
        except Exception:
            st.session_state.ticket_rows = None
            st.error('Tickets unavailable. Ensure the v2 database migration has been applied and retry.')
            return
    rows = st.session_state.ticket_rows
    a, b, c = st.columns(3)
    a.metric('Recent tickets', len(rows))
    b.metric('Open', sum(row['status'] == 'open' for row in rows))
    c.metric('Closed', sum(row['status'] == 'closed' for row in rows))
    if not rows:
        st.info('No tickets yet. Create one in the Assistant and confirm the request.')
    for row in rows:
        with st.container(border=True):
            st.caption(row['status'].upper() + ' / ' + row['created_at'])
            st.code(row['ticket_id'], language=None)
            st.text(row['issue'])
    st.caption('Source: PostgreSQL via MCP / list_tickets. Counts cover the displayed records only.')


def render_history():
    for i, item in enumerate(st.session_state.history):
        is_user = item['role'] == 'user'
        with st.chat_message(item['role'], avatar=':material/person:' if is_user else ':material/support_agent:'):
            if is_user:
                st.caption('YOU / ' + item.get('mode', 'TEXT'))
            else:
                st.caption('DESKPILOT / ' + ROUTE_LABELS.get(item.get('route'), 'RESPONSE'))
            st.text(item['text'])
            if item.get('sources'):
                with st.container(border=True):
                    st.caption('REFERENCES')
                    for source in item['sources']:
                        st.text(source)
            if item.get('trace'):
                render_inspector(item)
            if item.get('audio'):
                st.caption('SPOKEN ANSWER / LOCAL ' + item.get('engine', 'TTS').upper())
                st.audio(item['audio'], format=item['format'],
                         autoplay=i == st.session_state.autoplay_index)
            if item.get('voice_error'):
                st.warning('Speech playback failed. The validated text answer is available above.')
    st.session_state.autoplay_index = None


def render_confirmation(agent):
    pending = st.session_state.pending
    if not pending:
        return
    with st.container(border=True):
        st.markdown('**Confirm support request**')
        st.caption('A mock ticket will be created only after confirmation.')
        yes, no = st.columns(2)
        if yes.button('Create ticket', type='primary', use_container_width=True):
            st.session_state.pending = None
            handle(agent, pending['question'], voice=pending['voice'], confirmed=True,
                   request_id=pending['request_id'])
            st.rerun()
        if no.button('Cancel request', use_container_width=True):
            st.session_state.pending = None
            st.rerun()


def render_voice(agent):
    with st.expander('Voice question / record and listen', expanded=True):
        st.caption('Record up to 60 seconds. Your transcript uses the same security checks as typed requests.')
        pending = st.session_state.pending is not None
        audio = st.audio_input('Record your HR or IT question',
                               key=f'voice_{st.session_state.audio_epoch}', disabled=pending)
        if st.button('Send voice question', type='primary', disabled=audio is None or pending,
                     use_container_width=True):
            raw = audio.getvalue()
            digest = hashlib.sha256(raw).hexdigest()
            if digest == st.session_state.last_audio:
                st.warning('This recording has already been sent. Record a new question.')
                return
            try:
                with st.spinner('Transcribing your question…'):
                    transcript = transcribe(raw)
                handle(agent, transcript, voice=True)
                st.session_state.last_audio = digest
                st.session_state.audio_epoch += 1
                st.rerun()
            except GeminiError as exc:
                st.error(f'Transcription failed: {exc.status_code} {exc.code}. Check Gemini free-tier access.')
            except Exception:
                st.error('Transcription failed. Check audio format or record a shorter question.')


def main():
    # All HTML is static presentation, never interpolated user/model content.
    st.markdown(f'<style>{(ROOT / "assets" / "deskpilot.css").read_text(encoding="utf-8")}</style>',
                unsafe_allow_html=True)
    init_state()
    page = sidebar()
    if page == 'Support tickets':
        render_tickets()
        return
    st.markdown('''<div class="dp-masthead"><span>WORKSPACE / ASSISTANT</span>
        <span class="dp-demo">LOCAL DEMO</span></div>''', unsafe_allow_html=True)
    st.title('Workplace helpdesk.')
    st.markdown('''<p class="dp-lede">Find company policies, check your employee records,
        or request IT support. Ask in text or with your microphone.</p>''', unsafe_allow_html=True)
    st.markdown('''<div class="dp-capabilities"><div><span>01 / KNOWLEDGE</span><strong>Policy sources</strong></div>
        <div><span>02 / EMPLOYEE DATA</span><strong>PostgreSQL · MCP</strong></div>
        <div><span>03 / SAFETY</span><strong>Shared guardrails</strong></div></div>''', unsafe_allow_html=True)

    if not os.getenv('GEMINI_API_KEY'):
        st.error('Set GEMINI_API_KEY in .env, then restart the application.')
        st.stop()
    try:
        agent = get_agent()
    except Exception:
        st.error('Unable to initialize DeskPilot. Check configuration and policy files.')
        st.stop()

    if not st.session_state.history:
        st.markdown('<div class="dp-section-label">QUICK QUESTIONS</div>', unsafe_allow_html=True)
        st.caption('Start with one of these common workplace requests.')
        cols = st.columns(2)
        for i, (label, prompt) in enumerate(SUGGESTIONS):
            if cols[i % 2].button(label + '  →', key=f'suggestion_{i}', use_container_width=True):
                handle(agent, prompt)
                st.rerun()

    st.markdown('<div class="dp-section-label">CONVERSATION</div>', unsafe_allow_html=True)
    if not st.session_state.history:
        st.markdown('''<div class="dp-empty"><span>READY TO HELP</span>
            <strong>What can we help you with?</strong>
            <p>Ask about HR or IT. Policy answers include their supporting references.</p></div>''',
                    unsafe_allow_html=True)
    render_history()
    render_confirmation(agent)
    render_voice(agent)
    st.caption('Synthetic data only · HR and IT scope · Voice and text share the same agent')
    question = st.chat_input('Ask about HR or IT…', max_chars=1000,
                             disabled=st.session_state.pending is not None)
    if question:
        handle(agent, question)
        st.rerun()


if __name__ == '__main__':
    main()
