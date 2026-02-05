import json
import os
import urllib.parse
from fastapi import FastAPI
from fastapi import HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from neo4j_viz import Node, Relationship, VisualizationGraph
from neo4j import GraphDatabase
from dotenv import load_dotenv

app = FastAPI(title="Neo4j Demo Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


load_dotenv()
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "neo4j")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "neo4j")


def _node_caption(node) -> str:
    for key in ("name", "title", "id"):
        if key in node:
            return str(node.get(key))
    labels = list(getattr(node, "labels", []))
    return labels[0] if labels else "Node"


def _node_description(node) -> str:
    for key in ("description", "desc", "summary"):
        if key in node:
            return str(node.get(key))
    return "No description"


def _node_type(node) -> str:
    labels = list(getattr(node, "labels", []))
    return labels[0] if labels else "Node"


def _format_prop_value(value):
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    return value


def _all_node_props(node):
    props = {k: _format_prop_value(v) for k, v in dict(node).items()}
    labels = list(getattr(node, "labels", []))
    if labels:
        props["labels"] = labels
    return props


def _relationship_caption(rel) -> str:
    return getattr(rel, "type", "REL")


def _relationship_description(rel) -> str:
    if "description" in rel:
        return str(rel.get("description"))
    return "Relationship"


def _all_rel_props(rel):
    return {k: _format_prop_value(v) for k, v in dict(rel).items()}


def fetch_graph(cypher: str):
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    nodes_by_id = {}
    relationships = []

    def run_tx(tx):
        result = tx.run(cypher)
        for record in result:
            if not {"a", "r", "b"}.issubset(record.keys()):
                continue
            a = record["a"]
            b = record["b"]
            r = record["r"]

            a_id = getattr(a, "element_id", None) or str(a.id)
            b_id = getattr(b, "element_id", None) or str(b.id)

            if a_id not in nodes_by_id:
                nodes_by_id[a_id] = Node(
                    id=a_id,
                    size=34,
                    caption=_node_caption(a),
                    properties={
                        "type": _node_type(a),
                        "description": _node_description(a),
                        **_all_node_props(a),
                    },
                )

            if b_id not in nodes_by_id:
                nodes_by_id[b_id] = Node(
                    id=b_id,
                    size=34,
                    caption=_node_caption(b),
                    properties={
                        "type": _node_type(b),
                        "description": _node_description(b),
                        **_all_node_props(b),
                    },
                )

            relationships.append(
                Relationship(
                    source=a_id,
                    target=b_id,
                    caption=_relationship_caption(r),
                    properties={
                        "type": _relationship_caption(r),
                        "description": _relationship_description(r),
                        **_all_rel_props(r),
                    },
                )
            )

    with driver.session(database=NEO4J_DATABASE) as session:
        session.execute_read(run_tx)

    driver.close()
    return list(nodes_by_id.values()), relationships


def build_graph_html(cypher: str) -> str:
    try:
        nodes, relationships = fetch_graph(cypher)
    except Exception as exc:
        message = (
            "Could not connect to Neo4j. "
            "Check NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, and NEO4J_DATABASE."
        )
        raise HTTPException(status_code=500, detail=f"{message} {exc}") from exc

    vg = VisualizationGraph(nodes=nodes, relationships=relationships)
    vg.resize_nodes(node_radius_min_max=(20, 36))
    rendered = vg.render(show_hover_tooltip=True)

    if hasattr(rendered, "data"):
        html = rendered.data
    elif isinstance(rendered, str):
        html = rendered
    else:
        html = str(rendered)

    tooltip_css = """
    <style>
      .nvl-toolbar,
      .nvl-toolbar-container,
      .nvl-toolbar-button,
      .nvl-controls,
      .nvl-zoom-controls,
      .nvl-zoom-in,
      .nvl-zoom-out,
      .nvl-download,
      .nvl-fullscreen,
      [data-testid="nvl-toolbar"],
      [data-testid="nvl-zoom-in"],
      [data-testid="nvl-zoom-out"],
      [data-testid="nvl-download"] {
        display: none !important;
      }
      .tooltip, [role="tooltip"], .nvl-tooltip, .nvl-tooltip-content, .nvl-tooltip-body {
        max-width: 420px !important;
        max-height: 320px !important;
        overflow: auto !important;
        word-break: break-word !important;
        z-index: 9999 !important;
        font-size: 12px !important;
        line-height: 1.35 !important;
        padding: 10px 12px !important;
        border-radius: 8px !important;
        box-shadow: 0 8px 24px rgba(15, 23, 42, 0.2) !important;
      }
      .nvl-tooltip.pinned,
      [role="tooltip"].pinned,
      .tooltip.pinned {
        position: fixed !important;
        max-height: 70vh !important;
        overflow: auto !important;
        z-index: 10000 !important;
        pointer-events: auto !important;
      }
    </style>
    """
    pin_script = """
    <script>
      (function () {
        let observer = null;
        let lastMouse = { x: 0, y: 0 };

        function clamp(value, min, max) {
          return Math.min(Math.max(value, min), max);
        }

        function positionTooltip(tooltip) {
          if (!tooltip) return;
          const rect = tooltip.getBoundingClientRect();
          const margin = 12;
          const width = rect.width || 360;
          const height = rect.height || 240;

          let left = lastMouse.x + 16;
          let top = lastMouse.y + 16;

          const maxLeft = window.innerWidth - width - margin;
          const maxTop = window.innerHeight - height - margin;

          left = clamp(left, margin, Math.max(margin, maxLeft));
          top = clamp(top, margin, Math.max(margin, maxTop));

          tooltip.style.position = 'fixed';
          tooltip.style.left = left + 'px';
          tooltip.style.top = top + 'px';
          tooltip.style.right = 'auto';
          tooltip.style.bottom = 'auto';
        }

        function findTooltip() {
          return (
            document.querySelector('.nvl-tooltip') ||
            document.querySelector('[role="tooltip"]') ||
            document.querySelector('.tooltip')
          );
        }

        function unpin() {
          const tooltip = findTooltip();
          if (!tooltip) return;
          tooltip.classList.remove('pinned');
          tooltip.removeAttribute('data-pinned');
          tooltip.removeAttribute('data-pinned-html');
          if (observer) {
            observer.disconnect();
            observer = null;
          }
        }

        document.addEventListener('mousemove', function (event) {
          lastMouse = { x: event.clientX, y: event.clientY };
          const tooltip = findTooltip();
          if (!tooltip) return;
          if (!tooltip.classList.contains('pinned')) {
            positionTooltip(tooltip);
          }
        });

        document.addEventListener('click', function () {
          setTimeout(function () {
            const tooltip = findTooltip();
            if (!tooltip) return;
            const html = tooltip.innerHTML;
            if (!html || html.trim().length === 0) return;

            tooltip.setAttribute('data-pinned', '1');
            tooltip.setAttribute('data-pinned-html', html);
            tooltip.classList.add('pinned');
            positionTooltip(tooltip);

            if (!observer) {
              observer = new MutationObserver(function () {
                if (tooltip.getAttribute('data-pinned') === '1') {
                  const pinnedHtml = tooltip.getAttribute('data-pinned-html');
                  if (pinnedHtml && tooltip.innerHTML !== pinnedHtml) {
                    tooltip.innerHTML = pinnedHtml;
                  }
                }
              });
              observer.observe(tooltip, { childList: true, subtree: true, characterData: true });
            }
          }, 0);
        });

        document.addEventListener('keydown', function (event) {
          if (event.key === 'Escape') {
            unpin();
          }
        });
      })();
    </script>
    """
    if "<html" not in html.lower():
        html = f"<!doctype html><html><head><meta charset='utf-8'>{tooltip_css}</head><body>{html}{pin_script}</body></html>"
    else:
        html = html.replace("</head>", f"{tooltip_css}</head>")
        html = html.replace("</body>", f"{pin_script}</body>")
    return html


@app.get("/api/graph/html", response_class=HTMLResponse)
def get_graph_html(cypher: str | None = None):
    query = cypher or "MATCH (a)-[r]->(b) RETURN a,r,b LIMIT 25"
    return HTMLResponse(build_graph_html(query))


@app.post("/api/query")
def run_query(payload: dict):
    query = payload.get("query", "").strip()
    cypher = payload.get("cypher") or "MATCH (a)-[r]->(b) RETURN a,r,b LIMIT 25"
    message = "Here is the visualization for your query."
    if not query:
        message = "Showing the graph from your Neo4j database."
    encoded = urllib.parse.quote(cypher, safe="")
    return {"message": message, "graphUrl": f"/api/graph/html?cypher={encoded}"}
