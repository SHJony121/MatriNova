import { useState } from "react";
import { useLive } from "../../hooks/useLive";
import { ago, when } from "../../services/format";
import { admin, type Role, type SignInState } from "../../services/platformApi";
import { ROLE_LABELS } from "../account/Account";
import { En } from "../layout/UI";
import { Loading, StateBadge, Title } from "./parts";

/** Who signed in and out, when, on what device, and how each session ended. */
export function SignIns() {
  const { data, error, refresh } = useLive(admin.sessions);
  const [role, setRole] = useState<Role | "">("");
  const [state, setState] = useState<SignInState | "">("");
  const rows = (data ?? []).filter((s) => (!role || s.role === role) && (!state || s.state === state));
  return (
    <>
      <Title bn="লগইন ও লগআউট" en="Sign-ins and sign-outs" error={error} onRefresh={refresh}>
        <select aria-label="ভূমিকা · Role" value={role} onChange={(e) => setRole(e.target.value as Role | "")}>
          <option value="">সবাই · Everyone</option>
          {Object.entries(ROLE_LABELS).map(([k, v]) => (
            <option key={k} value={k}>
              {v.bn} · {v.en}
            </option>
          ))}
        </select>
        <select
          aria-label="অবস্থা · State"
          value={state}
          onChange={(e) => setState(e.target.value as SignInState | "")}
        >
          <option value="">সব অবস্থা · Any state</option>
          <option value="online">অনলাইন · Online</option>
          <option value="signed_in">লগইন আছে · Signed in</option>
          <option value="signed_out">লগআউট · Signed out</option>
        </select>
      </Title>
      {!data ? (
        !error && <Loading />
      ) : (
        <section className="care-card">
          <div className="table-scroll">
            <table className="mini-table">
              <thead>
                <tr>
                  <th>কে · Who</th>
                  <th>অবস্থা · State</th>
                  <th>লগইন · Signed in</th>
                  <th>শেষ ব্যবহার · Last active</th>
                  <th>লগআউট · Signed out</th>
                  <th>ডিভাইস · Device</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((s) => (
                  <tr key={s.id}>
                    <td>
                      {s.name}
                      <small>
                        {s.username} · {ROLE_LABELS[s.role].en}
                      </small>
                    </td>
                    <td>
                      <StateBadge state={s.state} />
                    </td>
                    <td className="numeric">{when(s.signedInAt)}</td>
                    <td className="numeric">{ago(s.lastSeenAt)}</td>
                    <td className="numeric">
                      {when(s.signedOutAt)}
                      {s.reason && <small>{s.reason}</small>}
                    </td>
                    <td>{s.device}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!rows.length && <p className="small-note">এই বাছাইয়ে কিছু নেই। Nothing matches.</p>}
          <p className="small-note">
            অনলাইন = শেষ কয়েক মিনিটে ব্যবহার করেছেন। লগইন আছে = সেশন খোলা, কিন্তু এখন ব্যবহার করছেন না।
            <En>
              Online: used in the last few minutes. Signed in: session still open but not in use. The latest 200 are
              shown.
            </En>
          </p>
        </section>
      )}
    </>
  );
}
