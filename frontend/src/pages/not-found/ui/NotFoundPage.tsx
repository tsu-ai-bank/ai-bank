export function NotFoundPage() {
  return (
    <main
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        minHeight: "100vh",
        gap: "16px",
        textAlign: "center",
        padding: "24px",
      }}
    >
      <h1>404</h1>
      <p>Такой страницы не существует</p>
    </main>
  );
}
