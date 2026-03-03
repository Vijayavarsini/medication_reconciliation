import { useState } from "react";
import api from "../api/api";
import RiskBadge from "../components/RiskBadge";

export default function Reconciliation() {
  const [subjectId, setSubjectId] = useState("");
  const [hadmId, setHadmId] = useState("");
  const [data, setData] = useState(null);

  const fetchReconciliation = async () => {
    const res = await api.get(
      `/reconciliation/${subjectId}/${hadmId}`
    );
    setData(res.data);
  };

  return (
    <div>
      <h2>Reconciliation</h2>

      <input
        placeholder="Subject ID"
        onChange={(e) => setSubjectId(e.target.value)}
      />

      <input
        placeholder="Admission ID"
        onChange={(e) => setHadmId(e.target.value)}
      />

      <button onClick={fetchReconciliation}>Fetch</button>

      {data && (
        <div>
          <h3>Risk Score:</h3>
          <RiskBadge level={data.risk.level} />

          <h3>DDI Alerts</h3>
          {data.ddi_alerts.map((ddi, i) => (
            <div key={i}>
              <b>{ddi.drug_a}</b> + <b>{ddi.drug_b}</b>
              <p>{ddi.evidence}</p>
            </div>
          ))}

          <h3>Duplicate Therapy</h3>
          {data.therapeutic_duplication_alerts?.map((dup, i) => (
            <div key={i}>
              <b>{dup.therapeutic_class}</b>
              <p>{dup.reason}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
