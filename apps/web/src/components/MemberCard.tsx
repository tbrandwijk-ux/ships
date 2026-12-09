import type { Member } from '@keel/schema';

/** Small card for the selected member (progressive disclosure). */
export function MemberCard({ member, onClose }: { member: Member; onClose: () => void }) {
  const material = member.material === 'aluminium' ? 'aluminium' : 'staal';
  return (
    <div className="card member">
      <div className="card-title row">
        <span>{member.name}</span>
        <button className="link" onClick={onClose} aria-label="Sluiten">
          ×
        </button>
      </div>
      <dl className="details">
        {member.profile && (
          <>
            <dt>Profiel</dt>
            <dd>{member.profile.designation}</dd>
          </>
        )}
        {member.thickness_mm != null && (
          <>
            <dt>Dikte</dt>
            <dd>{member.thickness_mm} mm</dd>
          </>
        )}
        {member.web_height_mm != null && (
          <>
            <dt>Hoogte</dt>
            <dd>{member.web_height_mm} mm</dd>
          </>
        )}
        <dt>Materiaal</dt>
        <dd>{material}</dd>
        {member.area_m2 != null && (
          <>
            <dt>Oppervlak</dt>
            <dd>{member.area_m2.toFixed(2)} m²</dd>
          </>
        )}
      </dl>
    </div>
  );
}
