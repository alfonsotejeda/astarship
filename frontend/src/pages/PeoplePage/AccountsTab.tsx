import { useState } from "react";
import { Button } from "@/components/Button/Button";
import { DataTable } from "@/components/DataTable/DataTable";
import type { Column } from "@/components/DataTable/DataTable";
import { Drawer } from "@/components/Drawer/Drawer";
import { Field } from "@/components/Field/Field";
import { FilterBar } from "@/components/FilterBar/FilterBar";
import { LoadError, LoadingPanel } from "@/components/QueryStatus/QueryStatus";
import type { BackendRole } from "@/lib/api/auth";
import type { Account, RoleChange } from "@/lib/api/people";
import { BACKEND_ROLE_LABEL, matchesAccount } from "@/lib/people";
import type { QueryState } from "./shared";

const ROLE_OPTIONS = (Object.keys(BACKEND_ROLE_LABEL) as BackendRole[]).map(role => ({
  value: role,
  label: BACKEND_ROLE_LABEL[role],
}));

function accountsText(count: number) {
  return count === 1 ? "1 cuenta" : `${count} cuentas`;
}

type AccountsTabProps = {
  accounts: QueryState<Account[]>;
  myId?: number;
  selectedId?: number;
  onSelect: (account: Account) => void;
};

// Every account with its role: someone who signed up is a tourist until an admin changes it
export function AccountsTab({ accounts, myId, selectedId, onSelect }: AccountsTabProps) {
  const [query, setQuery] = useState("");
  const [role, setRole] = useState("");

  if (accounts.isPending) return <LoadingPanel />;
  if (accounts.isError) {
    return (
      <LoadError
        title="No se pudieron cargar las cuentas"
        error={accounts.error}
        onRetry={() => accounts.refetch()}
      />
    );
  }

  const rows = (accounts.data ?? []).filter(account => matchesAccount(account, query, role));

  const columns: Column<Account>[] = [
    {
      key: "name",
      label: "Nombre",
      render: account => (
        <span className="people__guide-name">
          {account.name}
          {account.id === myId && <span className="people__muted"> (tú)</span>}
        </span>
      ),
    },
    { key: "email", label: "Email" },
    {
      key: "role",
      label: "Rol",
      render: account => BACKEND_ROLE_LABEL[account.role],
      sortValue: account => BACKEND_ROLE_LABEL[account.role],
      exportValue: account => BACKEND_ROLE_LABEL[account.role],
    },
  ];

  return (
    <>
      <FilterBar
        summary={accountsText(rows.length)}
        onReset={() => {
          setQuery("");
          setRole("");
        }}
      >
        <Field
          id="accounts-query"
          label="Buscar cuenta"
          placeholder="Nombre o email"
          value={query}
          onChange={event => setQuery(event.target.value)}
        />
        <Field
          id="accounts-role"
          label="Rol"
          options={[{ value: "", label: "Cualquier rol" }, ...ROLE_OPTIONS]}
          value={role}
          onChange={event => setRole(event.target.value)}
        />
      </FilterBar>

      <DataTable
        title="Cuentas"
        subtitle="Quien se registra en la web entra como turista."
        columns={columns}
        rows={rows}
        defaultSort={{ key: "name", dir: "asc" }}
        onRowClick={onSelect}
        selectedKey={selectedId}
        exportable
        footer="Pulsa una cuenta para cambiarle el rol."
        emptyText="No hay cuentas con estos filtros."
      />
    </>
  );
}

type RoleDrawerProps = {
  account: Account;
  isMe: boolean;
  isSaving: boolean;
  onSave: (change: RoleChange) => void;
  onClose: () => void;
};

export function RoleDrawer({ account, isMe, isSaving, onSave, onClose }: RoleDrawerProps) {
  const [role, setRole] = useState<BackendRole>(account.role);
  const [specialty, setSpecialty] = useState("");
  const [age, setAge] = useState("");
  const [showErrors, setShowErrors] = useState(false);

  const ageValue = Number(age);
  const errors = {
    specialty: role === "guide" && !specialty.trim() ? "Escribe la especialidad del guía." : undefined,
    age:
      role === "tourist" && !(age && Number.isInteger(ageValue) && ageValue >= 0 && ageValue <= 120)
        ? "Escribe una edad entre 0 y 120."
        : undefined,
  };
  const unchanged = role === account.role;

  function save() {
    if (Object.values(errors).some(Boolean)) {
      setShowErrors(true);
      return;
    }
    if (role === "guide") onSave({ role, specialty: specialty.trim() });
    else if (role === "tourist") onSave({ role, age: ageValue });
    else onSave({ role });
  }

  return (
    <Drawer
      title={account.name}
      meta={<span className="people__muted">{account.email}</span>}
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancelar
          </Button>
          <Button variant="primary" disabled={isSaving || isMe || unchanged} onClick={save}>
            Cambiar rol
          </Button>
        </>
      }
    >
      <p className="people__muted">
        Rol actual: <strong>{BACKEND_ROLE_LABEL[account.role]}</strong>. Conserva su email y su contraseña.
      </p>
      {isMe ? (
        <p className="people__muted">No puedes cambiar tu propio rol: pídeselo a otro administrador.</p>
      ) : (
        <>
          <Field
            id="role-new"
            label="Nuevo rol"
            options={ROLE_OPTIONS}
            value={role}
            onChange={event => setRole(event.target.value as BackendRole)}
          />
          {role === "guide" && !unchanged && (
            <Field
              id="role-specialty"
              label="Especialidad"
              required
              value={specialty}
              error={showErrors ? errors.specialty : undefined}
              onChange={event => setSpecialty(event.target.value)}
            />
          )}
          {role === "tourist" && !unchanged && (
            <Field
              id="role-age"
              label="Edad"
              type="number"
              required
              min={0}
              max={120}
              value={age}
              error={showErrors ? errors.age : undefined}
              onChange={event => setAge(event.target.value)}
            />
          )}
          <p className="people__muted">
            Si todavía tiene datos con su rol actual (reservas, grupos, actividades, paquetes…), no se puede
            cambiar: habría que quitárselos antes.
          </p>
        </>
      )}
    </Drawer>
  );
}
