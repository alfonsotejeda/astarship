import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { exportPdf } from "@/lib/pdf";
import { DataTable } from "./DataTable";
import type { Column } from "./DataTable";

vi.mock("@/lib/pdf", () => ({ exportPdf: vi.fn() }));

type Row = { id: number; name: string; effort: number };

const rows: Row[] = [
  { id: 1, name: "Beta", effort: 2 },
  { id: 2, name: "Alpha", effort: 1 },
  { id: 3, name: "Gamma", effort: 3 },
];

const columns: Column<Row>[] = [
  { key: "name", label: "Nombre" },
  { key: "effort", label: "Esfuerzo", align: "right", exportValue: row => `${row.effort} pts` },
];

function renderedRows() {
  return within(screen.getByRole("table"))
    .getAllByRole("row")
    .slice(1)
    .map(row => within(row).getAllByRole("cell").map(cell => cell.textContent));
}

describe("DataTable", () => {
  it("ordena las filas al pulsar una cabecera y alterna la dirección", async () => {
    const user = userEvent.setup();
    render(<DataTable rows={rows} columns={columns} />);

    expect(renderedRows()).toEqual([
      ["Beta", "2"],
      ["Alpha", "1"],
      ["Gamma", "3"],
    ]);

    await user.click(screen.getByRole("button", { name: /Nombre/ }));
    expect(renderedRows()).toEqual([
      ["Alpha", "1"],
      ["Beta", "2"],
      ["Gamma", "3"],
    ]);
    expect(screen.getByRole("columnheader", { name: /Nombre/ })).toHaveAttribute("aria-sort", "ascending");

    await user.click(screen.getByRole("button", { name: /Nombre/ }));
    expect(renderedRows()).toEqual([
      ["Gamma", "3"],
      ["Beta", "2"],
      ["Alpha", "1"],
    ]);
    expect(screen.getByRole("columnheader", { name: /Nombre/ })).toHaveAttribute("aria-sort", "descending");
  });

  it("usa sortValue para ordenar celdas que muestran componentes", async () => {
    const user = userEvent.setup();
    const sortableColumns: Column<Row>[] = [
      { key: "name", label: "Nombre" },
      {
        key: "effort",
        label: "Esfuerzo",
        sortable: true,
        sortValue: row => row.effort,
        render: row => <strong>{row.effort} puntos</strong>,
      },
    ];
    render(<DataTable rows={rows} columns={sortableColumns} />);

    await user.click(screen.getByRole("button", { name: /Esfuerzo/ }));

    expect(renderedRows()).toEqual([
      ["Alpha", "1 puntos"],
      ["Beta", "2 puntos"],
      ["Gamma", "3 puntos"],
    ]);
  });

  it("exporta a PDF las filas ordenadas y los valores de exportación", async () => {
    const user = userEvent.setup();
    render(
      <DataTable
        rows={rows}
        columns={columns}
        title="Actividades"
        subtitle="Todas"
        defaultSort={{ key: "name", dir: "desc" }}
        exportable
      />,
    );

    await user.click(screen.getByRole("button", { name: "Exportar PDF" }));

    expect(exportPdf).toHaveBeenCalledWith({
      title: "Actividades",
      filter: "Todas",
      columns: ["Nombre", "Esfuerzo"],
      rows: [
        ["Gamma", "3 pts"],
        ["Beta", "2 pts"],
        ["Alpha", "1 pts"],
      ],
    });
  });

  it("muestra el texto vacío cuando no hay filas", () => {
    render(<DataTable rows={[]} columns={columns} emptyText="Sin actividades" />);

    expect(screen.getByText("Sin actividades")).toBeInTheDocument();
  });
});
