import { useState } from "react";
import { useLabel } from "../../hooks/useLanguage";
import { Trash2 } from "lucide-react";
import { useLive } from "../../hooks/useLive";
import { ago } from "../../services/format";
import { admin, type AdminFamily } from "../../services/platformApi";
import { PROGRAM_LABELS } from "../care/MotherProfileCard";
import { En, ErrorBox, Modal } from "../layout/UI";
import { Loading, Title } from "./parts";

const load = async () => {
  const [families, users] = await Promise.all([admin.families(), admin.users()]);
  return { families, workers: users.filter((u) => u.role === "health_worker" && u.active) };
};

/** Who looks after which family. Results and phone numbers are not part of the admin's view. */
export function Families() {
  const label = useLabel();
  const { data, error, refresh } = useLive(load);
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState("");
  const [erasing, setErasing] = useState<AdminFamily>();

  const assign = async (family: AdminFamily, workerId: string | null) => {
    setBusy(family.id);
    setProblem("");
    try {
      await admin.assign(family.id, workerId);
    } catch (e) {
      setProblem((e as Error).message);
    }
    await refresh();
    setBusy("");
  };

  return (
    <>
      <Title
        bn="পরিবার বণ্টন"
        en="Families and their health workers"
        error={error || problem}
        onRefresh={refresh}
      />
      {!data ? (
        !error && <Loading />
      ) : (
        <section className="care-card">
          <div className="table-scroll">
            <table className="mini-table">
              <thead>
                <tr>
                  <th>মা<En>Mother</En></th>
                  <th>স্বাস্থ্যকর্মী<En>Health worker</En></th>
                  <th>লগইন<En>Login</En></th>
                  <th>স্ক্রিনিং<En>Screenings</En></th>
                  <th>
                    <span className="sr-only">Erase</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.families.map((f) => (
                  <tr key={f.id} className={f.workerId ? "" : "attention-row"}>
                    <td>
                      {f.mother}
                      <small>
                        {f.program ? PROGRAM_LABELS[f.program] : "—"}
                        {f.facility ? ` · ${f.facility}` : ""}
                      </small>
                    </td>
                    <td>
                      <select
                        aria-label={`${f.mother}: স্বাস্থ্যকর্মী`}
                        value={f.workerId ?? ""}
                        disabled={busy === f.id}
                        onChange={(e) => void assign(f, e.target.value || null)}
                      >
                        <option value="">{label("কেউ নেই", "Not assigned")}</option>
                        {f.workerId && !data.workers.some((w) => w.id === f.workerId) && (
                          <option value={f.workerId}>{f.workerName} (disabled)</option>
                        )}
                        {data.workers.map((w) => (
                          <option key={w.id} value={w.id}>
                            {w.name} ({w.families})
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="numeric">{f.account ?? "—"}</td>
                    <td className="numeric">
                      {f.screenings}
                      <small>{f.lastActivityAt ? ago(f.lastActivityAt) : ""}</small>
                    </td>
                    <td>
                      <button
                        type="button"
                        className="icon-button danger-text"
                        aria-label={`${f.mother}: তথ্য মুছুন · Erase`}
                        onClick={() => setErasing(f)}
                      >
                        <Trash2 size={16} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!data.families.length && <p className="small-note">এখনও কোনো পরিবার নেই।<En>No families yet.</En></p>}
          <p className="small-note">
            বদলানোর সাথে সাথে আগের কর্মীর প্রবেশ বন্ধ হয়। পরীক্ষার ফল এখানে দেখানো হয় না।
            <En>The previous worker loses access immediately. Health results are not shown to admins.</En>
          </p>
        </section>
      )}
      {erasing && (
        <Modal title="পরিবারের সব তথ্য মুছুন" onClose={() => setErasing(undefined)}>
          <Erase
            family={erasing}
            onDone={() => {
              setErasing(undefined);
              void refresh();
            }}
          />
        </Modal>
      )}
    </>
  );
}

function Erase({ family, onDone }: { family: AdminFamily; onDone: () => void }) {
  const [typed, setTyped] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <form
      className="form-stack"
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        try {
          await admin.erase(family.id);
          onDone();
        } catch (problem) {
          setError((problem as Error).message);
          setBusy(false);
        }
      }}
    >
      <p>
        <b>{family.mother}</b>: প্রোফাইল, {family.screenings}টি স্ক্রিনিং, ল্যাব ফল, ভাউচার ও লগইন স্থায়ীভাবে মুছে
        যাবে।
        <En>
          Her profile, {family.screenings} screening(s), lab results, vouchers and login are erased for good. This
          cannot be undone.
        </En>
      </p>
      <label>
        নিশ্চিত করতে ERASE লিখুন<En>Type ERASE to confirm</En>
        <input value={typed} onChange={(e) => setTyped(e.target.value)} autoComplete="off" />
      </label>
      <ErrorBox>{error}</ErrorBox>
      <button type="submit" className="button danger full" disabled={busy || typed !== "ERASE"}>
        <Trash2 size={16} /> স্থায়ীভাবে মুছুন<En>Erase permanently</En>
      </button>
    </form>
  );
}
