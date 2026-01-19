from fastapi import FastAPI, Depends, BackgroundTasks, HTTPException
from sqlalchemy.orm import Session
from fastapi.middleware.cors import CORSMiddleware
from .database import get_db, GraphNode, GraphEdge, init_db, SessionLocal, DocumentChunk
from .graph_engine import generate_graph

app = FastAPI()

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def on_startup():
    try:
        init_db()
    except Exception as e:
        print(f"Error initializing DB (might be connection issue in sandbox): {e}")

def run_graph_generation():
    """Wrapper to run graph generation in background with its own session."""
    db = SessionLocal()
    try:
        generate_graph(db)
    except Exception as e:
        print(f"Error during graph generation: {e}")
    finally:
        db.close()

@app.post("/graph/generate")
async def generate_graph_endpoint(background_tasks: BackgroundTasks):
    """Triggers the processing of raw chunks into graph nodes."""
    background_tasks.add_task(run_graph_generation)
    return {"message": "Graph generation started in background."}

@app.get("/graph/data")
def get_graph_data(db: Session = Depends(get_db)):
    """Returns a JSON object with nodes (id, label, group) and links (source, target, weight)."""
    nodes = db.query(GraphNode).all()
    edges = db.query(GraphEdge).all()

    return {
        "nodes": [{"id": n.id, "label": n.label, "group": n.group} for n in nodes],
        "links": [{"source": e.source, "target": e.target, "relation": e.relation, "weight": e.weight} for e in edges]
    }

@app.get("/node/{node_id}")
def get_node_details(node_id: str, db: Session = Depends(get_db)):
    """Returns details for a specific node, including content if it's a chunk."""
    node = db.query(GraphNode).filter(GraphNode.id == node_id).first()
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")

    details = {
        "id": node.id,
        "label": node.label,
        "group": node.group,
        "content": None
    }

    if node_id.startswith("chunk_"):
        try:
            chunk_id = int(node_id.split("_")[1])
            chunk = db.query(DocumentChunk).filter(DocumentChunk.id == chunk_id).first()
            if chunk:
                details["content"] = chunk.content
        except ValueError:
            pass

    return details
