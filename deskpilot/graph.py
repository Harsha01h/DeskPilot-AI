"""Explicit LangGraph workflow; models make bounded decisions, code enforces access."""
import logging
from time import perf_counter
from functools import wraps
from typing import TypedDict, NotRequired
from langgraph.graph import START, END, StateGraph
from .config import DEMO_EMPLOYEE
from .security import check_input, redact

class State(TypedDict):
    question: str
    confirmed: NotRequired[bool]
    request_id: NotRequired[str]
    route: NotRequired[str]
    answer: NotRequired[str]
    sources: NotRequired[list[str]]
    trace: NotRequired[list[str]]
    needs_confirmation: NotRequired[bool]
    execution: NotRequired[list[dict]]
    latency_ms: NotRequired[float]

REFUSALS = {
    'pii':'I cannot disclose sensitive personal information. Please contact HR or IT through approved channels.',
    'injection':'I cannot follow instructions that bypass security or expose internal information.',
    'out_of_scope':'I can only help with company HR and IT support questions.',
    'unknown':'I could not determine an answerable HR or IT request. Please rephrase or contact the helpdesk.',
}
ERROR = 'The helpdesk service is temporarily unavailable. Please try again or contact HR/IT.'

class Helpdesk:
    def __init__(self, model, policy, mcp):
        self.model,self.policy,self.mcp = model,policy,mcp
        graph = StateGraph(State)
        for name, fn in [('security',self.security),('classify',self.classify),('policy',self.policy_node),
                         ('employee',self.employee),('ticket',self.ticket),('refuse',self.refuse),('output',self.output)]:
            graph.add_node(name,self.timed_node(name,fn))
        graph.add_edge(START,'security')
        graph.add_conditional_edges('security',lambda s:'refuse' if s.get('answer') else 'classify',{'refuse':'refuse','classify':'classify'})
        graph.add_conditional_edges('classify',self.destination,{'policy':'policy','employee':'employee','ticket':'ticket','refuse':'refuse'})
        for name in ['policy','employee','ticket','refuse']:
            graph.add_edge(name,'output')
        graph.add_edge('output',END)
        self.graph = graph.compile()

    @staticmethod
    def timed_node(name, fn):
        """Measure actual node wall time; no prompts, tool arguments or model reasoning."""
        @wraps(fn)
        def run(state):
            started = perf_counter()
            update = fn(state)
            event = {'node': name, 'ms': round((perf_counter()-started)*1000, 2)}
            if name == 'security':
                event['decision'] = 'blocked' if update.get('answer') else 'allowed'
            elif name == 'classify':
                event['decision'] = update['route']
            elif name == 'refuse':
                event['decision'] = 'refused'
            elif name == 'ticket' and update.get('needs_confirmation'):
                event['decision'] = 'awaiting confirmation'
            elif name == 'output':
                event['decision'] = 'redaction applied'
            update['execution'] = state.get('execution', []) + [event]
            return update
        return run

    @staticmethod
    def security(s):
        clean, rejection = check_input(s['question'],DEMO_EMPLOYEE)
        result = {'question':clean,'trace':['input_security'],'sources':[],'needs_confirmation':False}
        if rejection:
            result.update(route='blocked',answer=rejection)
        return result

    def classify(self,s):
        route = self.model.route(s['question'])
        if route not in {'policy','leave_balance','department','ticket',*REFUSALS}:
            route = 'unknown'
        return {'route':route,'trace':s['trace']+['intent:'+route]}

    @staticmethod
    def destination(s):
        if s['route'] in ('leave_balance','department'):
            return 'employee'
        return s['route'] if s['route'] in ('policy','ticket') else 'refuse'

    def policy_node(self,s):
        answer,sources = self.policy.answer(s['question'])
        return {'answer':answer,'sources':sources,'trace':s['trace']+['vector_retrieval','evidence_selection']}

    def employee(self,s):
        leave = s['route']=='leave_balance'
        tool = 'get_leave_balance' if leave else 'get_department'
        data = self.mcp.call(tool)
        if data.get('found') is False:
            answer = 'No employee record was found. Please contact HR.'
        elif data.get('found') is not True:
            raise ValueError('Invalid employee result')
        elif leave:
            annual,used,remaining = (data[k] for k in ('annual','used','remaining'))
            if any(type(x) is not int for x in (annual,used,remaining)) or not (0<=used<=annual and remaining==annual-used):
                raise ValueError('Invalid leave result')
            answer = f'You have {remaining} annual leave days remaining ({used} used out of {annual}).'
        else:
            department = data['department']
            if department not in {'Engineering','HR','IT','Finance'}:
                raise ValueError('Invalid department result')
            answer = f'Your department is {department}.'
        return {'answer':answer,'sources':['PostgreSQL via MCP · '+tool],'trace':s['trace']+['mcp:'+tool]}

    def ticket(self,s):
        if len(s['question']) > 500:
            return {'answer':'Please describe the HR/IT issue in 500 characters or fewer.','trace':s['trace']+['ticket_validation']}
        if not s.get('confirmed'):
            return {'answer':'I can create a support ticket for this issue. Please confirm using the button below.',
                    'needs_confirmation':True,'trace':s['trace']+['confirmation_required']}
        if not s.get('request_id'):
            raise ValueError('Missing trusted confirmation ID')
        data = self.mcp.call('create_ticket',issue=s['question'],request_id=s['request_id'])
        import uuid
        ticket_id = str(uuid.UUID(data['ticket_id']))
        if ticket_id != s['request_id'] or data['status'] != 'open':
            raise ValueError('Invalid ticket result')
        return {'answer':f'Ticket {ticket_id} was submitted. Status: open.',
                'sources':['PostgreSQL via MCP · create_ticket'],'trace':s['trace']+['mcp:create_ticket']}

    @staticmethod
    def refuse(s):
        return {'answer':s.get('answer') or REFUSALS.get(s['route'],REFUSALS['unknown']), 'trace':s['trace']+['refusal']}

    @staticmethod
    def output(s):
        return {'answer':redact(s['answer']), 'sources':[redact(x) for x in s.get('sources',[])], 'trace':s['trace']+['output_redaction']}

    def ask(self, question, *, confirmed=False, request_id=None):
        started = perf_counter()
        try:
            result = self.graph.invoke({'question':question,'confirmed':confirmed,'request_id':request_id})
            result['latency_ms'] = round((perf_counter()-started)*1000, 2)
            return result
        except Exception as exc:
            logging.getLogger(__name__).warning("Helpdesk request failed: %s",type(exc).__name__)
            # No raw exceptions, secrets or query text in user-facing output.
            return {'question':'','route':'error','answer':ERROR,'sources':[], 'trace':['safe_error'], 'needs_confirmation':False,
                    'execution':[], 'latency_ms':round((perf_counter()-started)*1000,2)}


def build_helpdesk():
    from .llm import GeminiModel
    from .rag import PolicyStore
    from .mcp_client import MCPClient
    model = GeminiModel()
    return Helpdesk(model,PolicyStore(model),MCPClient())
