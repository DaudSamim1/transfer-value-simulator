export function Loading({ label = "Loading..." }: { label?: string }) {
  return (
    <div className="center-state">
      <div className="spinner" />
      {label}
    </div>
  );
}

export function ErrorState({ message }: { message: string }) {
  return <div className="error-banner">{message}</div>;
}

export function Empty({ label }: { label: string }) {
  return <div className="center-state">{label}</div>;
}
