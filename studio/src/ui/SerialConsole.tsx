export function SerialConsole({ text }: { text: string }) {
  return (
    <fieldset>
      <legend>Serial</legend>
      <pre
        style={{
          maxHeight: 200,
          overflow: "auto",
          background: "#111",
          color: "#0f0",
        }}
      >
        {text}
      </pre>
    </fieldset>
  );
}
