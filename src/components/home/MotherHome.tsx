import { PhoneCall, Stethoscope } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { En } from "../layout/UI";
import { HbeOgttBanner } from "../care/HbeOgttBanner";
import { EpiTimeline } from "../care/EpiTimeline";
import { VoucherCard } from "../passport/VoucherCard";

export function MotherCare() {
  const { careWorker } = useOfflineStore();
  return (
    <>
      <section className="care-card">
        <div className="care-card-head">
          <Stethoscope size={20} />
          <div>
            <strong>স্বাস্থ্যকর্মী</strong>
            <En>Health worker</En>
            <p>
              {careWorker
                ? [careWorker.name, careWorker.facility].filter(Boolean).join(" · ")
                : "এখনও নির্ধারিত হয়নি"}
            </p>
          </div>
          <a className="button danger" href="tel:999">
            <PhoneCall size={17} /> ৯৯৯
          </a>
        </div>
      </section>
      <HbeOgttBanner />
      <VoucherCard />
      <EpiTimeline />
    </>
  );
}
