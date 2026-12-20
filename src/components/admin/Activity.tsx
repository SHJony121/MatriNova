import { useState } from "react";
import { useLabel } from "../../hooks/useLanguage";
import { useLive } from "../../hooks/useLive";
import { when } from "../../services/format";
import { admin, type ActivityEntry } from "../../services/platformApi";
import { En } from "../layout/UI";
import { Loading, Title } from "./parts";

const WORDS: Record<string, string> = {
  login: "signed in",
  logout: "signed out",
  "password.change": "changed their password",
  "password.reset": "reset the password of",
  "user.create": "created the account",
  "user.change": "changed the account",
  "session.end": "ended the sessions of",
  "family.assign": "assigned family",
  "family.unassign": "removed the health worker of family",
  "family.erase": "erased the data of family",
  "voucher.issue": "issued voucher",
  "voucher.redeem": "redeemed voucher",
  "access.denied": "was refused access to",
  sync: "synced records",
  export: "downloaded an export",
  maintenance: "changed maintenance mode",
  "sample.load": "loaded the sample families",
};

export function describe(a: ActivityEntry) {
  const who = a.username ?? "Someone";
  if (a.action === "login" && a.outcome !== "ok") return `${who}: failed sign-in`;
  return [who, WORDS[a.action] ?? a.action, a.target !== a.username && a.target].filter(Boolean).join(" ");
}

/** Append-only record of who did what. It holds no health results. */
export function Activity() {
  const label = useLabel();
  const [only, setOnly] = useState<"" | "signin" | "problems">("");
  return (
    <Log key={only} only={only || undefined}>
      <select aria-label="কী দেখাবেন · Show" value={only} onChange={(e) => setOnly(e.target.value as typeof only)}>
        <option value="">{label("সব কাজ", "Everything")}</option>
        <option value="signin">{label("লগইন ও লগআউট", "Sign-ins and sign-outs")}</option>
        <option value="problems">{label("ব্যর্থ ও প্রত্যাখ্যাত", "Failed and refused")}</option>
      </select>
    </Log>
  );
}

function Log({ only, children }: { only?: "signin" | "problems"; children: React.ReactNode }) {
  const { data, error, refresh } = useLive(() => admin.activity(only));
  const [older, setOlder] = useState<ActivityEntry[]>([]);
  const [end, setEnd] = useState(false);
  const [problem, setProblem] = useState("");
  const rows = [...(data ?? []), ...older.filter((o) => !data?.some((d) => d.id === o.id))];
  return (
    <>
      <Title bn="কার্যবিবরণী" en="Activity log" error={error || problem} onRefresh={refresh}>
        {children}
      </Title>
      {!data ? (
        !error && <Loading />
      ) : (
        <section className="care-card">
          <div className="table-scroll">
            <table className="mini-table">
              <thead>
                <tr>
                  <th>সময়<En>When</En></th>
                  <th>কী হয়েছে<En>What happened</En></th>
                  <th>ফল<En>Outcome</En></th>
                  <th>বিস্তারিত<En>Detail</En></th>
                </tr>
              </thead>
              <tbody>
                {rows.map((a) => (
                  <tr key={a.id}>
                    <td className="numeric">{when(a.at)}</td>
                    <td>{describe(a)}</td>
                    <td>
                      <span className={`state-badge ${a.outcome === "ok" ? "good" : "bad"}`}>{a.outcome}</span>
                    </td>
                    <td>{a.detail}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!rows.length && <p className="small-note">এখনও কিছু নেই।<En>Nothing yet.</En></p>}
          {rows.length >= 100 && !end && (
            <button
              type="button"
              className="button subtle full"
              onClick={async () => {
                try {
                  const more = await admin.activity(only, rows[rows.length - 1].at);
                  setOlder([...older, ...more]);
                  setEnd(more.length < 100);
                } catch (e) {
                  setProblem((e as Error).message);
                }
              }}
            >
              আরও পুরোনো<En>Older</En>
            </button>
          )}
          <p className="small-note">
            ১৮০ দিন রাখা হয়। কোনো স্বাস্থ্য ফল এখানে লেখা হয় না।
            <En>Kept for 180 days. No health results are written here.</En>
          </p>
        </section>
      )}
    </>
  );
}
