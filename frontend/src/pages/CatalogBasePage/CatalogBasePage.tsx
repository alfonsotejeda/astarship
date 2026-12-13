import { useState } from "react";
import type { Tone } from "@/components/Alert/tones";
import { Button } from "@/components/Button/Button";
import { DataTable } from "@/components/DataTable/DataTable";
import type { Column } from "@/components/DataTable/DataTable";
import { Dialog } from "@/components/Dialog/Dialog";
import { Drawer } from "@/components/Drawer/Drawer";
import { Field } from "@/components/Field/Field";
import { PageHeader } from "@/components/PageHeader/PageHeader";
import { LoadError, LoadingPanel } from "@/components/QueryStatus/QueryStatus";
import { Toast } from "@/components/Toast/Toast";
import {
  useActivityTypes,
  useCategories,
  useCreateCategory,
  useDeleteCategory,
  useRenameCategory,
} from "@/lib/api/catalogs";
import type { ActivityTypeItem, Category } from "@/lib/api/catalogs";
import { CATEGORY_NAME_MAX, categoryErrorText, categoryNameError } from "@/lib/catalogBase";
import "./CatalogBasePage.css";

type ToastMessage = { tone: Tone; text: string };

// null: creating a new category
type Editing = { category: Category | null };

function categoriesText(count: number) {
  return count === 1 ? "1 categoría" : `${count} categorías`;
}

const CATEGORY_COLUMNS: Column<Category>[] = [{ key: "name", label: "Nombre" }];

const TYPE_COLUMNS: Column<ActivityTypeItem>[] = [
  { key: "name", label: "Nombre" },
  { key: "code", label: "Código", render: type => <span className="catalog-base__mono">{type.code}</span> },
];

// The admin keeps the categories packages and activities are sorted into
export function CatalogBasePage() {
  const categories = useCategories();
  const activityTypes = useActivityTypes();
  const createCategory = useCreateCategory();
  const renameCategory = useRenameCategory();
  const deleteCategory = useDeleteCategory();

  const [editing, setEditing] = useState<Editing | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<Category | null>(null);
  const [toast, setToast] = useState<ToastMessage | null>(null);

  const list = categories.data ?? [];

  function handleSave(name: string) {
    const category = editing?.category;
    if (category) {
      renameCategory.mutate(
        { id: category.id, name },
        {
          onSuccess: renamed => {
            setEditing(null);
            setToast({ tone: "ok", text: `«${category.name}» ahora se llama «${renamed.name}».` });
          },
          onError: error =>
            setToast({ tone: "bad", text: `No se pudo renombrar. ${categoryErrorText(error.message)}` }),
        },
      );
    } else {
      createCategory.mutate(name, {
        onSuccess: created => {
          setEditing(null);
          setToast({ tone: "ok", text: `Creaste la categoría «${created.name}».` });
        },
        onError: error =>
          setToast({ tone: "bad", text: `No se pudo crear la categoría. ${categoryErrorText(error.message)}` }),
      });
    }
  }

  function handleDelete(category: Category) {
    deleteCategory.mutate(category.id, {
      onSuccess: () => {
        setConfirmDelete(null);
        setEditing(null);
        setToast({ tone: "ok", text: `Borraste la categoría «${category.name}».` });
      },
      onError: error => {
        setConfirmDelete(null);
        setToast({
          tone: "bad",
          text: `No se pudo borrar «${category.name}». ${categoryErrorText(error.message)}`,
        });
      },
    });
  }

  let categoriesPanel;
  if (categories.isPending) categoriesPanel = <LoadingPanel />;
  else if (categories.isError) {
    categoriesPanel = (
      <LoadError
        title="No se pudieron cargar las categorías"
        error={categories.error}
        onRetry={() => categories.refetch()}
      />
    );
  } else {
    categoriesPanel = (
      <DataTable
        title="Categorías"
        subtitle={categoriesText(list.length)}
        columns={CATEGORY_COLUMNS}
        rows={list}
        defaultSort={{ key: "name", dir: "asc" }}
        onRowClick={category => setEditing({ category })}
        selectedKey={editing?.category?.id}
        footer="Pulsa una categoría para renombrarla o borrarla."
        emptyText="Todavía no hay categorías. Crea la primera para poder clasificar actividades y paquetes."
      />
    );
  }

  let typesPanel;
  if (activityTypes.isPending) typesPanel = <LoadingPanel rows={3} />;
  else if (activityTypes.isError) {
    typesPanel = (
      <LoadError
        title="No se pudieron cargar los tipos de actividad"
        error={activityTypes.error}
        onRetry={() => activityTypes.refetch()}
      />
    );
  } else {
    typesPanel = (
      <DataTable
        title="Tipos de actividad"
        subtitle="Fijos: el generador reparte el itinerario entre estos tres."
        columns={TYPE_COLUMNS}
        rows={activityTypes.data ?? []}
        rowKey="code"
        footer="Las etiquetas, los colores y las proporciones del generador dependen de su código, así que no se cambian desde aquí."
        emptyText="No hay tipos de actividad."
      />
    );
  }

  return (
    <>
      <PageHeader
        title="Catálogo base"
        subtitle="Las categorías con las que se clasifican las actividades y se arman los paquetes."
        actions={
          <Button variant="secondary" icon="plus" onClick={() => setEditing({ category: null })}>
            Nueva categoría
          </Button>
        }
      />

      <div className="catalog-base__layout">
        <div className="catalog-base__content">{categoriesPanel}</div>

        {editing && (
          <CategoryDrawer
            key={editing.category?.id ?? "new"}
            category={editing.category}
            categories={list}
            isSaving={createCategory.isPending || renameCategory.isPending}
            onSave={handleSave}
            onDelete={() => editing.category && setConfirmDelete(editing.category)}
            onClose={() => setEditing(null)}
          />
        )}
      </div>

      {typesPanel}

      <Dialog
        open={confirmDelete !== null}
        title={`¿Borrar «${confirmDelete?.name ?? ""}»?`}
        onClose={() => setConfirmDelete(null)}
        actions={
          <>
            <Button variant="ghost" onClick={() => setConfirmDelete(null)}>
              Cancelar
            </Button>
            <Button
              variant="danger"
              disabled={deleteCategory.isPending}
              onClick={() => confirmDelete && handleDelete(confirmDelete)}
            >
              Borrar categoría
            </Button>
          </>
        }
      >
        <p>
          No se puede deshacer. Si alguna actividad, paquete o itinerario la usa, no se borrará y te diremos cuál.
        </p>
      </Dialog>

      {toast && (
        <div className="catalog-base__toast">
          <Toast tone={toast.tone} onClose={() => setToast(null)}>
            {toast.text}
          </Toast>
        </div>
      )}
    </>
  );
}

type CategoryDrawerProps = {
  category: Category | null;
  categories: Category[];
  isSaving: boolean;
  onSave: (name: string) => void;
  onDelete: () => void;
  onClose: () => void;
};

function CategoryDrawer({ category, categories, isSaving, onSave, onDelete, onClose }: CategoryDrawerProps) {
  const [name, setName] = useState(category?.name ?? "");
  const [showErrors, setShowErrors] = useState(false);

  const error = categoryNameError(name, categories, category?.id);
  const unchanged = category !== null && name.trim() === category.name;

  function save() {
    if (error) {
      setShowErrors(true);
      return;
    }
    onSave(name.trim());
  }

  return (
    <Drawer
      title={category ? category.name : "Nueva categoría"}
      onClose={onClose}
      footer={
        <>
          {category && (
            <Button variant="ghost" icon="trash" className="catalog-base__delete" onClick={onDelete}>
              Borrar
            </Button>
          )}
          <Button variant="ghost" onClick={onClose}>
            Cancelar
          </Button>
          <Button variant="primary" disabled={isSaving || unchanged} onClick={save}>
            {category ? "Renombrar" : "Crear categoría"}
          </Button>
        </>
      }
    >
      <form
        className="catalog-base__form"
        onSubmit={event => {
          event.preventDefault();
          if (!isSaving && !unchanged) save();
        }}
      >
        <Field
          id="category-name"
          label="Nombre"
          required
          maxLength={CATEGORY_NAME_MAX}
          value={name}
          error={showErrors ? error : undefined}
          hint={category ? "El nuevo nombre se verá en todas sus actividades y paquetes." : undefined}
          onChange={event => setName(event.target.value)}
        />
      </form>
    </Drawer>
  );
}
