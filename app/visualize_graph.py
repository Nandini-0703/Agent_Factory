from app.workflows.graph import build_graph

compiled = build_graph(checkpointer=None)

png_bytes = compiled.get_graph().draw_mermaid_png()
with open("workflow_graph.png", "wb") as f:
    f.write(png_bytes)

print("Graph saved as workflow_graph.png")