type ChartsProps = {
  graphUrl: string | null;
};

export default function Charts({ graphUrl }: ChartsProps) {
  if (!graphUrl) {
    return (
      <div
        style={{
          border: '1px dashed #cbd5f5',
          borderRadius: 8,
          padding: 20,
          textAlign: 'center',
          color: '#64748b'
        }}
      >
        No graph yet. Ask a question to render the demo.
      </div>
    );
  }

  return (
    <iframe
      title="neo4j-viz"
      src={`http://localhost:8000${graphUrl}`}
      scrolling="no"
      style={{
        width: '100%',
        height: 560,
        border: '1px solid #e5e7eb',
        borderRadius: 8,
        overflow: 'hidden'
      }}
    />
  );
}
