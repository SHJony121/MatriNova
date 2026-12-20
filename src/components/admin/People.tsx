import { useState } from "react";
import { useLabel } from "../../hooks/useLanguage";
import { UserPlus } from "lucide-react";
import { useLive } from "../../hooks/useLive";
import { useUser } from "../../hooks/useSession";
import { ago } from "../../services/format";
import { admin, type AdminUser, type Role, type TemporaryLogin } from "../../services/platformApi";
import type { ProgramType } from "../../types";
import { ROLE_LABELS } from "../account/Account";
import { NewLogin } from "../care/MotherLogin";
import { PROGRAM_LABELS } from "../care/MotherProfileCard";
import { En, ErrorBox, Modal } from "../layout/UI";
import { Loading, StateBadge, Title } from "./parts";

function RoleOptions() {
  const label = useLabel();
  return Object.entries(ROLE_LABELS).map(([key, role]) => (
    <option key={key} value={key}>{label(role.bn, role.en)}</option>
  ));
}

/** Accounts: create, disable, reset a password, or end someone's sessions. */
export function People() {
  const label = useLabel();
  const { data, error, refresh } = useLive(admin.users);
  const [search, setSearch] = useState("");
  const [role, setRole] = useState<Role | "">("");
  const [adding, setAdding] = useState(false);
  const [login, setLogin] = useState<TemporaryLogin>();
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);

  const act = async (question: string, work: () => Promise<unknown>) => {
    if (!window.confirm(question)) return;
    setBusy(true);
    setProblem("");
    try {
      await work();
      await refresh();
    } catch (e) {
      setProblem((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const wanted = search.trim().toLowerCase();
  const rows = (data ?? []).filter(
    (u) =>
      (!role || u.role === role) &&
      (!wanted || `${u.name} ${u.username} ${u.facility ?? ""}`.toLowerCase().includes(wanted)),
  );

  return (
    <>
      <Title bn="ব্যবহারকারী" en="People and accounts" error={error || problem} onRefresh={refresh}>
        <button type="button" className="button" onClick={() => setAdding(true)}>
          <UserPlus size={16} /> নতুন<En>Add</En>
        </button>
      </Title>
      <div className="supervisor-toolbar">
        <input
          type="search"
          aria-label="খুঁজুন · Search"
          placeholder={label("নাম খুঁজুন", "Search")}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <select aria-label="ভূমিকা · Role" value={role} onChange={(e) => setRole(e.target.value as Role | "")}>
          <option value="">{label("সবাই", "Everyone")}</option>
          <RoleOptions />
        </select>
      </div>
      {!data ? (
        !error && <Loading />
      ) : (
        <section className="care-card">
          <div className="table-scroll">
            <table className="mini-table">
              <thead>
                <tr>
                  <th>কে<En>Who</En></th>
                  <th>ভূমিকা<En>Role</En></th>
                  <th>অবস্থা<En>State</En></th>
                  <th>শেষ ব্যবহার<En>Last active</En></th>
                  <th>পরিবার<En>Families</En></th>
                  <th>ব্যবস্থা<En>Actions</En></th>
                </tr>
              </thead>
              <tbody>
                {rows.map((u) => (
                  <tr key={u.id} className={u.active ? "" : "disabled-row"}>
                    <td>
                      {u.name}
                      <small>
                        {u.username}
                        {u.facility ? ` · ${u.facility}` : ""}
                      </small>
                    </td>
                    <td>
                      {ROLE_LABELS[u.role].bn}<En>{ROLE_LABELS[u.role].en}</En>
                      {u.program && <small>{PROGRAM_LABELS[u.program]}</small>}
                    </td>
                    <td>
                      <AccountState user={u} />
                    </td>
                    <td className="numeric">{ago(u.lastSeenAt)}</td>
                    <td className="numeric">{u.role === "health_worker" ? u.families : "—"}</td>
                    <td>
                      <Actions user={u} busy={busy} act={act} onLogin={setLogin} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!rows.length && <p className="small-note">কেউ নেই।<En>Nobody matches.</En></p>}
        </section>
      )}
      {adding && (
        <Modal title="নতুন অ্যাকাউন্ট" onClose={() => setAdding(false)}>
          <AddPerson
            onDone={(made) => {
              setAdding(false);
              setLogin(made);
              void refresh();
            }}
          />
        </Modal>
      )}
      {login && (
        <Modal title="অ্যাকাউন্ট প্রস্তুত" onClose={() => setLogin(undefined)}>
          <NewLogin login={login} />
        </Modal>
      )}
    </>
  );
}

function Actions({
  user: u,
  busy,
  act,
  onLogin,
}: {
  user: AdminUser;
  busy: boolean;
  act: (question: string, work: () => Promise<unknown>) => Promise<void>;
  onLogin: (login: TemporaryLogin) => void;
}) {
  const me = useUser();
  if (u.id === me.id) return <small>আপনি<En>You</En></small>;
  return (
    <div className="row-actions">
      {u.openSessions > 0 && (
        <button
          type="button"
          disabled={busy}
          onClick={() =>
            act(`${u.name}: সব ডিভাইস থেকে লগআউট করাবেন?\nSign them out on every device?`, () => admin.signOut(u.id))
          }
        >
          লগআউট<En>Sign out</En>
        </button>
      )}
      {u.active && (
        <button
          type="button"
          disabled={busy}
          onClick={() =>
            act(
              `${u.name}: নতুন অস্থায়ী পাসওয়ার্ড দেবেন?\nReset the password? The old one stops working.`,
              async () => onLogin(await admin.resetPassword(u.id)),
            )
          }
        >
          পাসওয়ার্ড বদলান<En>Reset password</En>
        </button>
      )}
      <button
        type="button"
        disabled={busy}
        className={u.active ? "danger-text" : ""}
        onClick={() =>
          act(
            u.active
              ? `${u.name}: অ্যাকাউন্ট বন্ধ করবেন?\nDisable this account and sign them out?`
              : `${u.name}: আবার চালু করবেন?\nEnable this account again?`,
            () => admin.setActive(u.id, !u.active),
          )
        }
      >
        {u.active ? "বন্ধ করুন" : "চালু করুন"}<En>{u.active ? "Disable" : "Enable"}</En>
      </button>
    </div>
  );
}

function AccountState({ user }: { user: AdminUser }) {
  if (!user.active) return <span className="state-badge bad">বন্ধ<En>Disabled</En></span>;
  return (
    <>
      <StateBadge state={user.state} />
      {user.lockedSeconds > 0 && <small>লক, আর {user.lockedSeconds} সেকেন্ড<En>Locked after wrong passwords</En></small>}
      {user.mustChangePassword && <small>অস্থায়ী পাসওয়ার্ড<En>Temporary password</En></small>}
    </>
  );
}

function AddPerson({ onDone }: { onDone: (login: TemporaryLogin) => void }) {
  const label = useLabel();
  const [role, setRole] = useState<Role>("health_worker");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const families = useLive(admin.families, 60000).data?.filter((f) => !f.account) ?? [];
  return (
    <form
      className="form-stack"
      onSubmit={async (e) => {
        e.preventDefault();
        const form = new FormData(e.currentTarget);
        const text = (key: string) => String(form.get(key) ?? "").trim() || undefined;
        setBusy(true);
        setError("");
        try {
          onDone(
            await admin.addUser({
              username: text("username") ?? "",
              name: text("name") ?? "",
              role,
              program: text("program") as ProgramType | undefined,
              facility: text("facility"),
              patientId: text("patientId"),
            }),
          );
        } catch (problem) {
          setError((problem as Error).message);
          setBusy(false);
        }
      }}
    >
      <label>
        ভূমিকা<En>Role</En>
        <select value={role} onChange={(e) => setRole(e.target.value as Role)}>
          <RoleOptions />
        </select>
      </label>
      {role === "mother" && (
        <label>
          পরিবার<En>Family</En>
          <select name="patientId" required defaultValue="">
            <option value="" disabled>
              {label("বেছে নিন", "Choose")}
            </option>
            {families.map((f) => (
              <option key={f.id} value={f.id}>
                {f.mother}
              </option>
            ))}
          </select>
        </label>
      )}
      <label>
        নাম<En>Full name</En>
        <input name="name" required minLength={2} maxLength={80} />
      </label>
      <label>
        ব্যবহারকারীর নাম<En>Username</En>
        <input
          name="username"
          required
          minLength={3}
          maxLength={32}
          pattern="[A-Za-z0-9._\-]+"
          title="a-z, 0-9, . _ -"
          autoCapitalize="none"
          autoComplete="off"
        />
      </label>
      {role === "health_worker" && (
        <label>
          প্রোগ্রাম<En>Programme</En>
          <select name="program" required>
            {Object.entries(PROGRAM_LABELS).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </label>
      )}
      {(role === "health_worker" || role === "lab") && (
        <label>
          কেন্দ্র<En>Facility</En>
          <input name="facility" required={role === "lab"} maxLength={120} />
        </label>
      )}
      <p className="small-note">
        একটি অস্থায়ী পাসওয়ার্ড তৈরি হবে। <En>A temporary password is created and shown once.</En>
      </p>
      <ErrorBox>{error}</ErrorBox>
      <button type="submit" className="button full" disabled={busy}>
        তৈরি করুন<En>Create</En>
      </button>
    </form>
  );
}
