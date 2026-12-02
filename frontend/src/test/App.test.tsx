import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import App from "../App";
import { KpiCard, ShapBarChart, StatusBadge } from "../components/ui/Primitives";

describe("SupplyChain IQ Frontend Components", () => {
  it("renders AuthPage login screen when unauthenticated", () => {
    localStorage.clear();
    render(<App />);
    expect(screen.getByText(/AI Logistics Control Tower/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Enter Control Tower/i })).toBeInTheDocument();
  });

  it("renders KpiCard and StatusBadge with semantic styling", () => {
    render(
      <div>
        <KpiCard label="On-Time Delivery Rate" value="93.4%" icon={<span>%</span>} accent="emerald" />
        <StatusBadge value="Critical" />
      </div>
    );
    expect(screen.getByText("On-Time Delivery Rate")).toBeInTheDocument();
    expect(screen.getByText("93.4%")).toBeInTheDocument();
    expect(screen.getByText("Critical")).toBeInTheDocument();
  });

  it("renders ShapBarChart empty state when no attributions exist", () => {
    render(<ShapBarChart items={[]} />);
    expect(screen.getByText(/No SHAP attributions/i)).toBeInTheDocument();
  });
});
