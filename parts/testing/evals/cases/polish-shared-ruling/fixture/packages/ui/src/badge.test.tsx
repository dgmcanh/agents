import { expect, test } from "bun:test";
import { renderToString } from "react-dom/server";
import { Badge } from "./badge";

test("shows its count", () => {
  expect(renderToString(<Badge>3</Badge>)).toContain(">3<");
});
