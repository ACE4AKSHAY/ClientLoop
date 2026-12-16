import { describe, it, expect } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { initials, Badge, Dot, Empty, date } from "./common";
describe("workspace presentation", () => {
  it("identifies clients without remote avatars", () => {
    expect(initials("Cedar & Co")).toBe("CC");
    expect(initials("FinchPay")).toBe("FP");
  });
  it("preserves missing values", () => {
    expect(renderToStaticMarkup(<Badge />)).toContain("Unrated");
    expect(date(null)).toBe("No date");
  });
  it("renders plain text", () => {
    expect(renderToStaticMarkup(<Empty>{"<b>input</b>"}</Empty>)).toContain(
      "&lt;b&gt;",
    );
    expect(renderToStaticMarkup(<Dot value="in review" />)).toContain(
      "In review",
    );
  });
});
