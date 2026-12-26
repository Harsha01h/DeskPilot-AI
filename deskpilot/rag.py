"""Section-level RAG with persistent Chroma and exact-source answers."""
import hashlib
import json
import re
from threading import Lock
from .config import ROOT, env
from .security import INJECTION, redact, normalize

SECTION = re.compile(r'^##\s+([A-Z]+-\d+)\s*\|\s*(.+)$', re.M)

def load_passages(path=ROOT / 'policies'):
    passages = []
    for file in sorted(path.glob('*.md')):
        raw = file.read_text(encoding='utf-8')
        heading = raw.splitlines()[0].removeprefix('# ').strip()
        matches = list(SECTION.finditer(raw))
        for i, match in enumerate(matches):
            body = raw[match.end():matches[i+1].start() if i+1 < len(matches) else len(raw)].strip()
            if not body or INJECTION.search(normalize(body)) or INJECTION.search(normalize(heading+" / "+match.group(2))):
                continue
            passages.append({'id':match.group(1),'title':redact(heading+' / '+match.group(2)),
                             'source':file.name,'text':redact(body)})
    if not passages or len({p['id'] for p in passages}) != len(passages):
        raise ValueError('Policy sections missing or IDs not unique')
    return passages

class PolicyStore:
    def __init__(self, model):
        self.model = model
        self.lock = Lock()
        self.collection = None
        self.passages = {p['id']:p for p in load_passages()}

    def _index(self):
        import chromadb
        with self.lock:
            if self.collection is not None:
                return self.collection
            payload = list(self.passages.values())
            fingerprint = hashlib.sha256(json.dumps([payload,env('EMBEDDING_MODEL','gemini-embedding-001')],sort_keys=True).encode()).hexdigest()[:24]
            client = chromadb.PersistentClient(path=env('CHROMA_PATH',str(ROOT/'.chroma')))
            collection = client.get_or_create_collection(name='policies-'+fingerprint, metadata={'hnsw:space':'cosine'}, embedding_function=None)
            if collection.count() != len(payload):
                docs = [p['title']+'\n'+p['text'] for p in payload]
                collection.upsert(ids=[p['id'] for p in payload],documents=docs,
                                  embeddings=self.model.embed(docs),metadatas=[{'source':p['source'],'title':p['title']} for p in payload])
            self.collection = collection
            return collection

    def search(self, question, k=4):
        collection = self._index()
        result = collection.query(query_embeddings=self.model.embed([question]), n_results=min(k,len(self.passages)),include=['distances'])
        return [self.passages[id_] for id_ in result['ids'][0] if id_ in self.passages]

    def answer(self, question):
        passages = self.search(question)
        ids = self.model.select_evidence(question,passages)
        return grounded_answer(passages,ids)

def grounded_answer(passages, ids):
    allowed = {p['id']:p for p in passages}
    if not isinstance(ids,list) or not ids or any(not isinstance(i,str) or i not in allowed for i in ids):
        return 'I could not find an answer in the available HR/IT policies. Please contact HR or IT.', []
    chosen = [allowed[i] for i in list(dict.fromkeys(ids))[:2]]
    if any(INJECTION.search(normalize(p['text'])) or INJECTION.search(normalize(p['title'])) for p in chosen):
        return 'I could not find an answer in the available HR/IT policies. Please contact HR or IT.', []
    # No model-generated prose or fabricated citations can escape this boundary.
    answer = '\n\n'.join(p['text']+' ['+p['id']+']' for p in chosen)
    sources = [p['source']+' · '+p['id']+' · '+p['title'] for p in chosen]
    return answer,sources
