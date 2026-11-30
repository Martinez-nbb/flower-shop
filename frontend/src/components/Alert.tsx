import type { ReactNode } from "react";

interface AlertProps {
  type?: "error" | "success" | "info" | "warning";
  children: ReactNode;
}

export default function Alert({ type = "info", children }: AlertProps) {
  return (
    <div className={`alert alert-${type}`} role={type === "error" ? "alert" : "status"}>
      {children}
    </div>
  );
}
