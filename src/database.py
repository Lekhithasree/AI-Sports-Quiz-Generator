import json
from pathlib import Path

import chromadb
from chromadb.utils import embedding_functions


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = BASE_DIR / "data" / "sports_facts.json"
CHROMA_PATH = BASE_DIR / "chroma_db"
COLLECTION_NAME = "sports_history"

embedding_function = (
    embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name="all-MiniLM-L6-v2"
    )
)


def get_chroma_client():
    """Create a persistent local ChromaDB client."""
    return chromadb.PersistentClient(path=str(CHROMA_PATH))


def get_collection():
    """Return the sports-history ChromaDB collection."""
    client = get_chroma_client()

    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=embedding_function,
    )


def load_sports_facts():
    """Load historical sports facts from the JSON file."""
    if not DATA_FILE.exists():
        raise FileNotFoundError(
            f"Sports facts file was not found: {DATA_FILE}"
        )

    with DATA_FILE.open("r", encoding="utf-8") as file:
        return json.load(file)


def setup_and_populate_db():
    """Synchronize JSON sports facts with ChromaDB."""
    facts = load_sports_facts()
    collection = get_collection()

    documents = []
    metadatas = []
    ids = []

    for index, item in enumerate(facts):
        sport = item["sport"].strip()
        fact = item["fact"].strip()

        documents.append(fact)
        metadatas.append({"sport": sport})
        ids.append(f"{sport.lower()}_{index}")

    collection.upsert(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
    )

    return collection


def query_historic_facts(
    sport,
    query_text=None,
    n_results=4,
):
    """Retrieve relevant historical facts for the selected sport."""
    collection = setup_and_populate_db()

    available_count = collection.count()

    if available_count == 0:
        return []

    query_text = query_text or (
        f"{sport} history records tournaments rules achievements"
    )

    results = collection.query(
        query_texts=[query_text],
        n_results=min(n_results, available_count),
        where={"sport": sport},
    )

    documents = results.get("documents", [])

    if not documents:
        return []

    return documents[0]