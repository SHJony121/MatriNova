import { Link } from "react-router-dom";
import { En } from "../layout/UI";
import { screeningModules } from "../screeningModules";

export function ScreeningCards() {
  return (
    <div className="module-list">
      {Object.entries(screeningModules).map(([id, { title, english, time, icon: Icon }]) => (
        <Link key={id} to={`/screen/${id}`} className={`module-card ${id}`}>
          <span className="module-icon">
            <Icon size={20} />
          </span>
          <span>
            {title}
            <En>{english}</En>
          </span>
          <span className="duration">{time} সে.</span>
        </Link>
      ))}
    </div>
  );
}
