import React, { useEffect, useState, useRef, useCallback } from 'react';
import ForceGraph3D from 'react-force-graph-3d';
import * as THREE from 'three';

const KnowledgeGraph = () => {
  const [data, setData] = useState({ nodes: [], links: [] });
  const [selectedNode, setSelectedNode] = useState(null);
  const [nodeContent, setNodeContent] = useState(null);
  const fgRef = useRef();

  useEffect(() => {
    fetch('http://localhost:8000/graph/data')
      .then(res => res.json())
      .then(setData)
      .catch(err => console.error(err));
  }, []);

  useEffect(() => {
    if (selectedNode) {
        setNodeContent(null); // Reset while loading
        fetch(`http://localhost:8000/node/${selectedNode.id}`)
            .then(res => res.json())
            .then(data => setNodeContent(data.content))
            .catch(err => console.error(err));
    }
  }, [selectedNode]);

  const handleClick = useCallback(node => {
    const distance = 40;
    const distRatio = 1 + distance/Math.hypot(node.x, node.y, node.z);

    if (fgRef.current) {
        fgRef.current.cameraPosition(
            { x: node.x * distRatio, y: node.y * distRatio, z: node.z * distRatio },
            node,
            3000
        );
    }

    setSelectedNode(node);
  }, [fgRef]);

  return (
    <div className="relative w-full h-full">
        <div className="absolute top-4 left-4 z-10">
            <button
                className="bg-blue-600 hover:bg-blue-700 text-white font-bold py-2 px-4 rounded shadow transition-colors"
                onClick={() => {
                    fetch('http://localhost:8000/graph/generate', { method: 'POST' })
                        .then(res => res.json())
                        .then(alert('Generation started! Refresh page in a few moments.'))
                }}
            >
                Generate Graph
            </button>
        </div>

        <ForceGraph3D
            ref={fgRef}
            graphData={data}
            nodeLabel="label"
            nodeAutoColorBy="group"
            linkDirectionalArrowLength={3.5}
            linkDirectionalArrowRelPos={1}
            onNodeClick={handleClick}
            nodeThreeObject={node => {
                const geometry = new THREE.SphereGeometry(5);
                const material = new THREE.MeshLambertMaterial({
                    color: node.color || '#cccccc',
                    transparent: true,
                    opacity: 0.8
                });
                return new THREE.Mesh(geometry, material);
            }}
        />

        {selectedNode && (
            <div className="absolute top-0 right-0 w-1/3 h-full bg-gray-900 bg-opacity-95 text-white p-6 shadow-xl border-l border-gray-700 overflow-y-auto z-20 transition-transform duration-300 backdrop-blur-sm">
                <button
                    className="absolute top-4 right-4 text-gray-400 hover:text-white"
                    onClick={() => setSelectedNode(null)}
                >
                    ✕
                </button>
                <h2 className="text-2xl font-bold mb-4 border-b border-gray-700 pb-2 break-words">{selectedNode.label}</h2>
                <div className="space-y-4">
                    <div>
                        <span className="text-gray-400 text-sm uppercase">Type</span>
                        <p className="font-medium text-blue-400">{selectedNode.group}</p>
                    </div>
                    <div>
                        <span className="text-gray-400 text-sm uppercase">ID</span>
                        <p className="font-mono text-xs break-all">{selectedNode.id}</p>
                    </div>

                    {nodeContent ? (
                        <div className="mt-6 p-4 bg-gray-800 rounded border border-gray-700">
                            <h3 className="text-sm font-bold text-gray-400 mb-2 uppercase">Content</h3>
                            <p className="text-gray-200 whitespace-pre-wrap">{nodeContent}</p>
                        </div>
                    ) : (
                        <div className="mt-6 p-4 bg-gray-800 rounded border border-gray-700">
                             <p className="italic text-gray-500">
                                {selectedNode.id.startsWith("chunk_") ? "Loading content..." : "No detailed content available for this concept."}
                             </p>
                        </div>
                    )}
                </div>
            </div>
        )}
    </div>
  );
};

export default KnowledgeGraph;
