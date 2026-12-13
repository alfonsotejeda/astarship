import { useState } from "react";
import { Navigate, useNavigate, useParams } from "react-router";
import { useAuth } from "@/app/providers/auth/AuthContext";
import type { Tone } from "@/components/Alert/tones";
import { Button } from "@/components/Button/Button";
import { PageHeader } from "@/components/PageHeader/PageHeader";
import { Tabs } from "@/components/Tabs/Tabs";
import { Toast } from "@/components/Toast/Toast";
import { usePackages } from "@/lib/api/packages";
import {
  useAccounts,
  useAuthorizations,
  useChangeRole,
  useCreateGroup,
  useCreateGuide,
  useGuides,
  useSaveAuthorizations,
  useSaveTourist,
  useTravelGroups,
} from "@/lib/api/people";
import type { Account, GroupForm, GroupTourist, GuideForm, RoleChange, TouristForm } from "@/lib/api/people";
import { BACKEND_ROLE_LABEL, changedBoxes, changesText, pendingChanges, roleChangeErrorText } from "@/lib/people";
import type { PermissionDraft } from "@/lib/people";
import { AccountsTab, RoleDrawer } from "./AccountsTab";
import { GroupDrawer } from "./GroupDrawer";
import { GuideDrawer, GuidesTab } from "./GuidesTab";
import { byName } from "./shared";
import { TouristDrawer } from "./TouristDrawer";
import { TouristsTab } from "./TouristsTab";
import "./PeoplePage.css";

type ToastMessage = { tone: Tone; text: string };

type Tab = "guides" | "tourists" | "accounts";

// The side panel open, if any; a null tourist is a new one
type Editor =
  | { kind: "guide" }
  | { kind: "group" }
  | { kind: "tourist"; tourist: GroupTourist | null }
  | { kind: "role"; account: Account };

const TABS = [
  { key: "guides", label: "Guías y permisos" },
  { key: "tourists", label: "Turistas y grupos" },
  { key: "accounts", label: "Cuentas y roles" },
];

const SUBTITLES: Record<Tab, string> = {
  guides: "Qué puede hacer cada guía en cada paquete: generar sus itinerarios y validarlos.",
  tourists: "Cada turista pertenece a un grupo de viaje y se inscribe en uno o varios paquetes.",
  accounts: "Todas las cuentas y su rol. Quien se registra en la web es turista hasta que le cambias el rol.",
};

// /people/guides, /people/tourists and /people/accounts; one route, so unsaved permissions survive switching tabs
export function PeoplePage() {
  const { tab: tabParam } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const guides = useGuides();
  const packages = usePackages();
  const authorizations = useAuthorizations(packages.data?.map(pkg => pkg.id));
  const groups = useTravelGroups();
  const saveAuthorizations = useSaveAuthorizations();
  const createGuide = useCreateGuide();
  const createGroup = useCreateGroup();
  const saveTourist = useSaveTourist();
  const accounts = useAccounts();
  const changeRole = useChangeRole();
  const [draft, setDraft] = useState<PermissionDraft>({});
  const [editor, setEditor] = useState<Editor | null>(null);
  // Undefined until the user picks a group, so the default follows the loaded data
  const [groupId, setGroupId] = useState<number>();
  const [toast, setToast] = useState<ToastMessage | null>(null);

  if (tabParam !== "guides" && tabParam !== "tourists" && tabParam !== "accounts") return <Navigate to="/people/guides" replace />;

  const tab: Tab = tabParam;
  const saved = authorizations.data ?? [];
  const changes = pendingChanges(saved, draft);
  const changedCount = changedBoxes(saved, changes);
  const selectedGroup = groups.data?.find(group => group.id === groupId) ?? groups.data?.[0];

  function changeTab(key: string) {
    setEditor(null);
    navigate(`/people/${key}`);
  }

  function handleSavePermissions() {
    saveAuthorizations.mutate(changes, {
      onSuccess: () => {
        setDraft({});
        setToast({ tone: "ok", text: `Guardaste los permisos: ${changesText(changedCount)}.` });
      },
      onError: error => setToast({ tone: "bad", text: `No se pudieron guardar los permisos: ${error.message}` }),
    });
  }

  function handleCreateGuide(form: GuideForm) {
    createGuide.mutate(form, {
      onSuccess: guide => {
        setEditor(null);
        setToast({ tone: "ok", text: `Diste de alta a ${guide.name}. Márcale sus permisos en la tabla.` });
      },
      onError: error => setToast({ tone: "bad", text: `No se pudo dar de alta al guía: ${error.message}` }),
    });
  }

  function handleCreateGroup(form: GroupForm) {
    createGroup.mutate(form, {
      onSuccess: group => {
        setGroupId(group.id);
        setEditor(null);
        setToast({ tone: "ok", text: `Creaste el grupo «${group.name}». Ya puedes añadirle turistas.` });
      },
      onError: error => setToast({ tone: "bad", text: `No se pudo crear el grupo: ${error.message}` }),
    });
  }

  function handleSaveTourist(tourist: GroupTourist | null, form: TouristForm) {
    const before = tourist && selectedGroup ? { tourist, travel_group_id: selectedGroup.id } : null;
    const moved = before !== null && before.travel_group_id !== form.travel_group_id;
    const groupName = groups.data?.find(group => group.id === form.travel_group_id)?.name;

    saveTourist.mutate(
      { before, form },
      {
        onSuccess: savedTourist => {
          setGroupId(form.travel_group_id);
          setEditor(null);
          let text = `Guardaste los datos de ${savedTourist.name}.`;
          if (!before) text = `Diste de alta a ${savedTourist.name} en «${groupName}».`;
          else if (moved) text = `Guardaste los datos de ${savedTourist.name}. Ahora está en «${groupName}».`;
          setToast({ tone: "ok", text });
        },
        onError: error => setToast({ tone: "bad", text: `No se pudo guardar el turista: ${error.message}` }),
      },
    );
  }

  function handleChangeRole(account: Account, change: RoleChange) {
    changeRole.mutate(
      { userId: account.id, change },
      {
        onSuccess: changed => {
          setEditor(null);
          setToast({ tone: "ok", text: `${changed.name} ahora es ${BACKEND_ROLE_LABEL[changed.role].toLowerCase()}.` });
        },
        onError: error =>
          setToast({ tone: "bad", text: `No se pudo cambiar el rol. ${roleChangeErrorText(error.message)}` }),
      },
    );
  }

  const newGroupButton = (
    <Button variant="secondary" icon="plus" onClick={() => setEditor({ kind: "group" })}>
      Nuevo grupo
    </Button>
  );

  const actions =
    tab === "accounts" ? null : tab === "guides" ? (
      <>
        <Button variant="secondary" icon="plus" onClick={() => setEditor({ kind: "guide" })}>
          Nuevo guía
        </Button>
        <Button
          variant="primary"
          disabled={changes.length === 0 || saveAuthorizations.isPending}
          onClick={handleSavePermissions}
        >
          Guardar cambios
        </Button>
      </>
    ) : (
      <>
        {newGroupButton}
        <Button
          variant="primary"
          icon="plus"
          disabled={!selectedGroup}
          onClick={() => setEditor({ kind: "tourist", tourist: null })}
        >
          Nuevo turista
        </Button>
      </>
    );

  let drawer = null;
  if (editor?.kind === "guide") {
    drawer = <GuideDrawer isSaving={createGuide.isPending} onSave={handleCreateGuide} onClose={() => setEditor(null)} />;
  } else if (editor?.kind === "group") {
    drawer = (
      <GroupDrawer
        guides={byName(guides.data ?? [])}
        isSaving={createGroup.isPending}
        onSave={handleCreateGroup}
        onClose={() => setEditor(null)}
      />
    );
  } else if (editor?.kind === "role") {
    drawer = (
      <RoleDrawer
        // A fresh form for each account
        key={editor.account.id}
        account={editor.account}
        isMe={editor.account.id === user?.id}
        isSaving={changeRole.isPending}
        onSave={change => handleChangeRole(editor.account, change)}
        onClose={() => setEditor(null)}
      />
    );
  } else if (editor?.kind === "tourist" && selectedGroup) {
    drawer = (
      <TouristDrawer
        // A fresh form for each tourist
        key={editor.tourist?.id ?? "new"}
        tourist={editor.tourist}
        groupId={selectedGroup.id}
        groups={groups.data ?? []}
        packages={packages.data ?? []}
        isSaving={saveTourist.isPending}
        onSave={form => handleSaveTourist(editor.tourist, form)}
        onClose={() => setEditor(null)}
      />
    );
  }

  return (
    <>
      <PageHeader title="Personas" subtitle={SUBTITLES[tab]} actions={actions} />

      <Tabs items={TABS} value={tab} label="Secciones de personas" onChange={changeTab} />

      <div className="people__layout">
        <div className="people__content">
          {tab === "guides" ? (
            <GuidesTab
              guides={guides}
              packages={packages}
              authorizations={authorizations}
              saved={saved}
              draft={draft}
              changedCount={changedCount}
              onChange={(key, permissions) => setDraft(current => ({ ...current, [key]: permissions }))}
              onNewGuide={() => setEditor({ kind: "guide" })}
            />
          ) : tab === "accounts" ? (
            <AccountsTab
              accounts={accounts}
              myId={user?.id}
              selectedId={editor?.kind === "role" ? editor.account.id : undefined}
              onSelect={account => setEditor({ kind: "role", account })}
            />
          ) : (
            <TouristsTab
              groups={groups}
              packages={packages.data ?? []}
              selectedGroup={selectedGroup}
              selectedTouristId={editor?.kind === "tourist" ? editor.tourist?.id : undefined}
              newGroupButton={newGroupButton}
              onSelectGroup={id => {
                setGroupId(id);
                setEditor(null);
              }}
              onEditTourist={tourist => setEditor({ kind: "tourist", tourist })}
            />
          )}
        </div>

        {drawer}
      </div>

      {toast && (
        <div className="people__toast">
          <Toast tone={toast.tone} onClose={() => setToast(null)}>
            {toast.text}
          </Toast>
        </div>
      )}
    </>
  );
}
