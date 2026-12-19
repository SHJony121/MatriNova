import { AlertOctagon } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { hbeOgttSignal } from "../../services/careSchedule";

/**
 * Cross-module safety banner: HbA1c under-/over-reads with anemia and HbE/β-thal
 * trait (common in Bangladesh), so confirmatory testing is routed to 75g OGTT.
 */
export function HbeOgttBanner({ patientId }: { patientId?: string }) {
  const { screenings, labReports, active } = useOfflineStore();
  const id = patientId ?? active?.id;
  if (!id) return null;
  const signal = hbeOgttSignal(screenings, labReports, id);
  if (!signal.flagged) return null;
  return (
    <div className="care-banner danger" role="note" data-testid="hbe-ogtt-banner">
      <AlertOctagon size={22} />
      <div>
        <strong>
          রক্তস্বল্পতা / HbE থাকলে HbA1c নির্ভরযোগ্য নয় — রেফারেল স্বয়ংক্রিয়ভাবে 75g OGTT-তে
        </strong>
        <p>
          HbA1c is unreliable with anemia or HbE trait (common in Bangladesh). Diabetes
          confirmation is auto-routed to <b>75g OGTT</b>.
          {signal.hplc
            ? " (HPLC result on file.)"
            : signal.demoOnly
              ? " (Based on a demo anemia sample.)"
              : ""}
        </p>
      </div>
    </div>
  );
}
