from pydantic import Field, PrivateAttr

from ....values.models.value_model import ValueModel
from ..sources.file_id import FileId
from ..sources.import_specifier import ImportSpecifier
from .edge import Edge
from .node import Node
from .node_kind import NodeKind
from .source_dependency_kind import SourceDependencyKind
from .source_dependency_resolution import SourceDependencyResolution


class DependencyGraph(ValueModel):
    nodes: dict[FileId, Node] = Field(
        default_factory=dict[FileId, Node], description="Dependency nodes indexed by canonical file identity."
    )
    edges: list[Edge] = Field(default_factory=list[Edge], description="Observed directed dependency edges.")
    _outgoing_by_node: dict[FileId, list[Edge]] = PrivateAttr(default_factory=dict[FileId, list[Edge]])
    _incoming_by_node: dict[FileId, list[Edge]] = PrivateAttr(default_factory=dict[FileId, list[Edge]])

    def model_post_init(self, __context: object) -> None:
        self.rebuild_indexes()

    def rebuild_indexes(self) -> None:
        self._outgoing_by_node = {node_id: [] for node_id in self.nodes}
        self._incoming_by_node = {node_id: [] for node_id in self.nodes}
        for edge in self.edges:
            self._outgoing_by_node.setdefault(edge.from_id, []).append(edge)
            if edge.to_id is not None:
                self._incoming_by_node.setdefault(edge.to_id, []).append(edge)

    def add_node(self, node_id: FileId, *, kind: NodeKind = NodeKind.FILE) -> None:
        if node_id not in self.nodes:
            self.nodes[node_id] = Node(id=node_id, kind=kind)
        self._outgoing_by_node.setdefault(node_id, [])
        self._incoming_by_node.setdefault(node_id, [])

    def add_edge(
        self,
        from_id: FileId,
        to_id: FileId | None,
        *,
        specifier: ImportSpecifier,
        resolution: SourceDependencyResolution,
        kind: SourceDependencyKind = SourceDependencyKind.IMPORTS,
    ) -> None:
        self.add_node(from_id)
        if to_id is not None:
            self.add_node(to_id)
        edge = Edge(from_id=from_id, to_id=to_id, specifier=specifier, resolution=resolution, kind=kind)
        self.edges.append(edge)
        self._outgoing_by_node[from_id].append(edge)
        if to_id is not None:
            self._incoming_by_node[to_id].append(edge)

    def outgoing(self, node_id: FileId) -> tuple[Edge, ...]:
        return tuple(self._outgoing_by_node.get(node_id, ()))

    def incoming(self, node_id: FileId) -> tuple[Edge, ...]:
        return tuple(self._incoming_by_node.get(node_id, ()))

    def edges_between(self, source: FileId, target: FileId) -> tuple[Edge, ...]:
        return tuple(edge for edge in self._outgoing_by_node.get(source, ()) if edge.to_id == target)

    def has_node(self, node_id: FileId) -> bool:
        return node_id in self.nodes

    def node_ids(self) -> tuple[FileId, ...]:
        return tuple(self.nodes.keys())

    def sorted_nodes(self) -> tuple[Node, ...]:
        return tuple(self.nodes[node_id] for node_id in sorted(self.nodes))

    def sorted_edges(self) -> tuple[Edge, ...]:
        return tuple(sorted(self.edges, key=lambda edge: (edge.from_id, edge.to_id, edge.kind)))

    def subgraph(self, node_ids: set[FileId] | tuple[FileId, ...]) -> "DependencyGraph":
        selected = set(node_ids)
        graph = DependencyGraph()
        for node_id in sorted(selected):
            if node_id in self.nodes:
                graph.add_node(node_id, kind=self.nodes[node_id].kind)
        for edge in self.edges:
            if edge.from_id in selected and edge.to_id in selected:
                graph.add_edge(
                    edge.from_id, edge.to_id, specifier=edge.specifier, resolution=edge.resolution, kind=edge.kind
                )
        return graph

    def without_external_nodes(self, tracked_ids: set[FileId] | tuple[FileId, ...]) -> "DependencyGraph":
        return self.subgraph(set(tracked_ids))

    def tracked_edges(self, tracked_ids: set[FileId] | tuple[FileId, ...]) -> tuple[Edge, ...]:
        tracked = set(tracked_ids)
        return tuple(edge for edge in self.edges if edge.to_id in tracked)

    def external_edges(self, tracked_ids: set[FileId] | tuple[FileId, ...]) -> tuple[Edge, ...]:
        tracked = set(tracked_ids)
        return tuple(edge for edge in self.edges if edge.to_id not in tracked)
