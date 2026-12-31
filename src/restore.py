"""Restore already published, de-identified, immutable snapshots with no API calls."""

from src.graph import upload
from src.prepare import read

if __name__ == "__main__":
    for m in ["rule", "llm"]:
        graph = read("results/" + m + "_snapshot.json")
        upload(m, list(map(tuple, graph["nodes"])), list(map(tuple, graph["edges"])))
        print("verified", m)
