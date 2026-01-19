import os
import json
from sqlalchemy.orm import Session
from sqlalchemy import select, text
from .database import DocumentChunk, GraphNode, GraphEdge
from .llm_client import call_llm, extract_json_from_text

SYSTEM_PROMPT = """
You are an advanced AI system specialized in knowledge extraction and knowledge graph generation.
Your expertise includes identifying consistent entity references and meaningful relationships in text.
CRITICAL INSTRUCTION: All relationships (predicates) MUST be no more than 3 words maximum. Ideally 1-2 words. This is a hard limit.
"""

USER_PROMPT_TEMPLATE = """
Your task: Read the text below (delimited by triple backticks) and identify all Subject-Predicate-Object (S-P-O) relationships in each sentence. Then produce a single JSON array of objects, each representing one triple.

Follow these rules carefully:
- Entity Consistency: Use consistent names for entities.
- Atomic Terms: Identify distinct key terms.
- Unified References: Replace pronouns.
- CRITICAL INSTRUCTION: Predicates MUST be 1-3 words maximum.
- Standardize terminology.
- Make all the text of S-P-O text lower-case.

Output Requirements:
- Return only the JSON array, with each triple as an object containing "subject", "predicate", and "object".

Text to analyze (between triple backticks):
```
{text}
```
"""

def get_or_create_node(db: Session, node_id: str, label: str, group: str):
    node = db.query(GraphNode).filter(GraphNode.id == node_id).first()
    if not node:
        node = GraphNode(id=node_id, label=label, group=group)
        db.add(node)
        db.flush()
    return node

def create_edge(db: Session, source: str, target: str, relation: str, weight: float = 1.0):
    edge = db.query(GraphEdge).filter(
        GraphEdge.source == source,
        GraphEdge.target == target,
        GraphEdge.relation == relation
    ).first()

    if not edge:
        edge = GraphEdge(source=source, target=target, relation=relation, weight=weight)
        db.add(edge)

def process_chunk_node(db: Session, chunk: DocumentChunk):
    node_id = f"chunk_{chunk.id}"
    label = chunk.shloka_id if chunk.shloka_id else f"Chunk {chunk.id}"
    group = chunk.chunk_type if chunk.chunk_type else "DocumentChunk"

    get_or_create_node(db, node_id, label, group)
    return node_id

def extract_relationships(db: Session, chunk: DocumentChunk, chunk_node_id: str):
    model = os.getenv("LLM_MODEL", "llama3")
    prompt = USER_PROMPT_TEMPLATE.format(text=chunk.content)

    response = call_llm(model, prompt, system_prompt=SYSTEM_PROMPT)
    if not response:
        return

    triples = extract_json_from_text(response)
    if not triples:
        return

    for triple in triples:
        subj = triple.get("subject")
        pred = triple.get("predicate")
        obj = triple.get("object")

        if not (subj and pred and obj):
            continue

        subj_id = subj.lower().replace(" ", "_")
        obj_id = obj.lower().replace(" ", "_")

        get_or_create_node(db, subj_id, subj, "Concept")
        get_or_create_node(db, obj_id, obj, "Concept")

        create_edge(db, chunk_node_id, subj_id, "mentions", 0.5)
        create_edge(db, subj_id, obj_id, pred, 1.0)

def create_similarity_edges(db: Session, chunk: DocumentChunk, chunk_node_id: str, threshold: float = 0.5):
    if chunk.embedding is None:
        return

    siblings = db.scalars(
        select(DocumentChunk)
        .filter(DocumentChunk.id != chunk.id)
        .order_by(DocumentChunk.embedding.cosine_distance(chunk.embedding))
        .limit(5)
    ).all()

    for sibling in siblings:
        sibling_node_id = f"chunk_{sibling.id}"
        label = sibling.shloka_id if sibling.shloka_id else f"Chunk {sibling.id}"
        group = sibling.chunk_type if sibling.chunk_type else "DocumentChunk"
        get_or_create_node(db, sibling_node_id, label, group)

        create_edge(db, chunk_node_id, sibling_node_id, "similar_to", 0.8)

def generate_graph(db: Session):
    chunks = db.query(DocumentChunk).all()

    for chunk in chunks:
        chunk_node_id = process_chunk_node(db, chunk)
        extract_relationships(db, chunk, chunk_node_id)
        try:
            create_similarity_edges(db, chunk, chunk_node_id)
        except Exception as e:
            print(f"Skipping similarity for chunk {chunk.id}: {e}")

        db.commit()
