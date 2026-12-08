import { useState } from "react";
import { Alert } from "@/components/Alert/Alert";
import { Button } from "@/components/Button/Button";
import { Drawer } from "@/components/Drawer/Drawer";
import { Field } from "@/components/Field/Field";
import type { GroupForm, Guide } from "@/lib/api/people";

type GroupDrawerProps = {
  guides: Guide[];
  isSaving: boolean;
  onSave: (form: GroupForm) => void;
  onClose: () => void;
};

// The package and the dates come later, with the itinerary assigned to the group
export function GroupDrawer({ guides, isSaving, onSave, onClose }: GroupDrawerProps) {
  const [name, setName] = useState("");
  const [guideId, setGuideId] = useState(String(guides[0]?.id ?? ""));
  const [showErrors, setShowErrors] = useState(false);

  const canCreate = guides.length > 0;
  const nameError = name.trim() ? undefined : "Escribe el nombre del grupo.";

  function save() {
    if (nameError) {
      setShowErrors(true);
      return;
    }
    onSave({ name: name.trim(), guide_id: Number(guideId) });
  }

  return (
    <Drawer
      title="Nuevo grupo"
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancelar
          </Button>
          <Button variant="primary" disabled={isSaving || !canCreate} onClick={save}>
            Crear grupo
          </Button>
        </>
      }
    >
      {guides.length === 0 && <Alert tone="warn">Da de alta antes a un guía: cada grupo viaja con uno.</Alert>}

      <Field
        id="group-name"
        label="Nombre"
        required
        placeholder="Habana Noviembre A"
        value={name}
        error={showErrors ? nameError : undefined}
        onChange={event => setName(event.target.value)}
      />
      <Field
        id="group-guide"
        label="Guía"
        required
        hint="El paquete y las fechas los fija el itinerario que se le asigne."
        options={guides.map(guide => ({ value: String(guide.id), label: guide.name }))}
        value={guideId}
        disabled={guides.length === 0}
        onChange={event => setGuideId(event.target.value)}
      />
    </Drawer>
  );
}
