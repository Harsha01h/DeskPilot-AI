"""Validate dashboard records before rendering; never trust a tool result as HTML."""
from datetime import datetime
from uuid import UUID
from .security import redact, normalize


def list_recent(client):
    result = client.call('list_tickets')
    rows = result['tickets']
    if not isinstance(rows, list) or len(rows) > 50:
        raise ValueError('Invalid ticket list')
    safe = []
    for row in rows:
        if row['status'] not in {'open', 'closed'} or not isinstance(row['issue'], str):
            raise ValueError('Invalid ticket record')
        created = datetime.fromisoformat(row['created_at'])
        if created.tzinfo is None:
            raise ValueError('Missing ticket time zone')
        safe.append({'ticket_id': str(UUID(row['ticket_id'])), 'status': row['status'],
                     'issue': redact(normalize(row['issue']))[:500], 'created_at': created.isoformat()})
    return safe
