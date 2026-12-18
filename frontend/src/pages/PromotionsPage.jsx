import React, { useEffect, useMemo, useState } from "react";

function getCsrfToken() {
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : "";
}

async function apiFetch(url, options = {}) {
  const headers = {
    Accept: "application/json",
    ...(options.body ? { "Content-Type": "application/json" } : {}),
    ...(options.method && options.method !== "GET"
      ? { "X-CSRFToken": getCsrfToken() }
      : {}),
    ...(options.headers || {}),
  };
  const res = await fetch(url, {
    credentials: "same-origin",
    ...options,
    headers,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || data.detail || `Request failed (${res.status})`);
  }
  return data;
}

function StatusPopup({ popup, onClose }) {
  if (!popup) return null;
  const isError = popup.type === "error";
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      role="dialog"
      aria-modal="true"
    >
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl dark:border-slate-700 dark:bg-slate-900">
        <h3
          className={`text-lg font-semibold ${
            isError
              ? "text-rose-600 dark:text-rose-400"
              : "text-emerald-700 dark:text-emerald-400"
          }`}
        >
          {popup.title}
        </h3>
        <p className="mt-3 whitespace-pre-line text-sm text-slate-700 dark:text-slate-200">
          {popup.message}
        </p>
        <div className="mt-6 flex justify-end">
          <button
            type="button"
            onClick={onClose}
            className={`rounded-lg px-5 py-2 text-sm font-medium text-white ${
              isError
                ? "bg-rose-600 hover:bg-rose-700"
                : "bg-slate-900 hover:bg-slate-800 dark:bg-indigo-600 dark:hover:bg-indigo-500"
            }`}
          >
            OK
          </button>
        </div>
      </div>
    </div>
  );
}



const studentName = (s) =>
  s.full_name ||
  s.name ||
  s.student_name ||
  [s.first_name, s.last_name].filter(Boolean).join(" ") ||
  "(no name)";






export default function PromotionsPage() {
  const [section, setSection] = useState("manage"); // "manage" | "criteria" | "transfer"
  const [sessionName, setSessionName] = useState("");
  const [classArms, setClassArms] = useState([]);
  const [popup, setPopup] = useState(null);

  // Bulk promotion (/api/promotions/manage/<id>/)
  const [manageArmId, setManageArmId] = useState("");
  const [bulkTargetArmId, setBulkTargetArmId] = useState("");
  const [students, setStudents] = useState([]);
  const [selectedIds, setSelectedIds] = useState({});
  const [rowActions, setRowActions] = useState({});
  const [rowTargets, setRowTargets] = useState({});
  const [loadingManage, setLoadingManage] = useState(false);
  const [submittingManage, setSubmittingManage] = useState(false);

  // Criteria (/api/promotions/criteria/<id>/)
  const [criteriaArmId, setCriteriaArmId] = useState("");
  const [minOverallAvg, setMinOverallAvg] = useState("50.00");
  const [minSubjectsPassed, setMinSubjectsPassed] = useState(5);
  const [generalPassMark, setGeneralPassMark] = useState("40.00");
  const [subjectRows, setSubjectRows] = useState([]);
  const [loadingCriteria, setLoadingCriteria] = useState(false);
  const [savingCriteria, setSavingCriteria] = useState(false);

  // Transfer (/api/promotions/transfer/ & /api/promotions/transfer/process/)
  const [sourceArmId, setSourceArmId] = useState("");
  const [targetArmId, setTargetArmId] = useState("");
  const [transferReason, setTransferReason] = useState("");
  const [transferStudents, setTransferStudents] = useState([]);
  const [transferSelected, setTransferSelected] = useState({});
  const [recentTransfers, setRecentTransfers] = useState([]);
  const [loadingTransfer, setLoadingTransfer] = useState(false);
  const [submittingTransfer, setSubmittingTransfer] = useState(false);

  const showError = (message, title = "Action Failed") =>
    setPopup({ type: "error", title, message });
  const showSuccess = (message, title = "Saved") =>
    setPopup({ type: "success", title, message });

  useEffect(() => {
    apiFetch("/api/promotions/criteria/")
      .then((data) => {
        setSessionName(data.current_session?.name || "None set");
        const arms = data.class_arms || [];
        setClassArms(arms);
        if (arms[0]?.id) {
          const first = String(arms[0].id);
          setManageArmId((prev) => prev || first);
          setCriteriaArmId((prev) => prev || first);
        }
      })
      .catch((err) => showError(err.message));
  }, []);

  const loadManageArm = async (armId) => {
    if (!armId) return;
    setLoadingManage(true);
    try {
      const data = await apiFetch(`/api/promotions/manage/${armId}/`);
      const list = data.students || [];
      setStudents(list);
      const nextSel = {};
      const nextAct = {};
      const nextTgt = {};
      for (const s of list) {
        nextSel[s.id] = Boolean(s.evaluation?.eligible);
        nextAct[s.id] = s.default_action || "PROMOTE";
        nextTgt[s.id] = "";
      }
      setSelectedIds(nextSel);
      setRowActions(nextAct);
      setRowTargets(nextTgt);
    } catch (err) {
      showError(err.message);
    } finally {
      setLoadingManage(false);
    }
  };

  useEffect(() => {
    if (manageArmId) loadManageArm(manageArmId);
  }, [manageArmId]);

  useEffect(() => {
    if (!criteriaArmId) return;
    let cancelled = false;
    setLoadingCriteria(true);
    apiFetch(`/api/promotions/criteria/${criteriaArmId}/`)
      .then((data) => {
        if (cancelled) return;
        setMinOverallAvg(data.criteria?.minimum_overall_average ?? "50.00");
        setMinSubjectsPassed(data.criteria?.minimum_total_subjects_passed ?? 5);
        setGeneralPassMark(data.criteria?.general_subject_pass_mark ?? "40.00");
        setSubjectRows(data.subjects || []);
      })
      .catch((err) => {
        if (!cancelled) showError(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoadingCriteria(false);
      });
    return () => {
      cancelled = true;
    };
  }, [criteriaArmId]);

  const loadTransferData = async (armId) => {
    setLoadingTransfer(true);
    try {
      const query = armId ? `?source_arm=${armId}` : "";
      const data = await apiFetch(`/api/promotions/transfer/${query}`);
      if (data.current_session?.name) {
        setSessionName(data.current_session.name);
      }
      if (data.class_arms?.length) {
        setClassArms(data.class_arms);
      }
      setTransferStudents(data.students || []);
      setTransferSelected({});
      setRecentTransfers(data.recent_transfers || []);
    } catch (err) {
      showError(err.message);
    } finally {
      setLoadingTransfer(false);
    }
  };

  useEffect(() => {
    if (section === "transfer") {
      loadTransferData(sourceArmId);
    }
  }, [section, sourceArmId]);

  const counts = useMemo(() => {
    let eligible = 0;
    let repeating = 0;
    let selected = 0;
    for (const s of students) {
      if (s.evaluation?.eligible) eligible += 1;
      else repeating += 1;
      if (selectedIds[s.id]) selected += 1;
    }
    return { total: students.length, eligible, repeating, selected };
  }, [students, selectedIds]);

  const handleBulkSubmit = async (e) => {
    e.preventDefault();
    const chosen = students
      .filter((s) => selectedIds[s.id])
      .map((s) => ({
        id: s.id,
        action: rowActions[s.id] || "PROMOTE",
        target_class_arm_id: rowTargets[s.id] || bulkTargetArmId || null,
      }));

    if (!chosen.length) {
      showError("No students were selected.", "Selection Required");
      return;
    }

    setSubmittingManage(true);
    try {
      const res = await apiFetch(`/api/promotions/manage/${manageArmId}/`, {
        method: "POST",
        body: JSON.stringify({
          bulk_target_class_arm_id: bulkTargetArmId || null,
          students: chosen,
        }),
      });
      showSuccess(res.message, "Promotion Updated");
      await loadManageArm(manageArmId);
    } catch (err) {
      showError(err.message);
    } finally {
      setSubmittingManage(false);
    }
  };

  const handleCriteriaSubmit = async (e) => {
    e.preventDefault();
    if (!criteriaArmId) return;
    setSavingCriteria(true);
    try {
      const res = await apiFetch(`/api/promotions/criteria/${criteriaArmId}/`, {
        method: "POST",
        body: JSON.stringify({
          minimum_overall_average: minOverallAvg,
          minimum_total_subjects_passed: Number(minSubjectsPassed),
          general_subject_pass_mark: generalPassMark,
          subjects: subjectRows.map((row) => ({
            subject_id: row.subject_id,
            is_core: Boolean(row.is_core),
            pass_mark: row.pass_mark,
          })),
        }),
      });
      showSuccess(res.message, "Criteria Saved");
    } catch (err) {
      showError(err.message);
    } finally {
      setSavingCriteria(false);
    }
  };

  const handleTransferSubmit = async (e) => {
    e.preventDefault();
    const ids = Object.entries(transferSelected)
      .filter(([, checked]) => checked)
      .map(([id]) => Number(id));

    if (!ids.length) {
      showError("Select at least one student to transfer.", "Selection Required");
      return;
    }
    if (!targetArmId) {
      showError("Select a target class/arm for the transfer.", "Target Required");
      return;
    }

    setSubmittingTransfer(true);
    try {
      const res = await apiFetch("/api/promotions/transfer/process/", {
        method: "POST",
        body: JSON.stringify({
          student_ids: ids,
          target_class_arm: Number(targetArmId),
          transfer_reason: transferReason,
        }),
      });
      showSuccess(res.message, "Transfer Complete");
      setTransferReason("");
      await loadTransferData(sourceArmId);
    } catch (err) {
      showError(err.message);
    } finally {
      setSubmittingTransfer(false);
    }
  };

  return (
    <div className="space-y-6 p-4 text-slate-900 dark:text-slate-100 md:p-6">
      <StatusPopup popup={popup} onClose={() => setPopup(null)} />

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Promotions & Transfers
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Current Session:{" "}
            <span className="font-semibold text-slate-800 dark:text-slate-200">
              {sessionName || "Loading..."}
            </span>
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {[
            { id: "manage", label: "Bulk Promotion" },
            { id: "criteria", label: "Promotion Criteria" },
            { id: "transfer", label: "Student Transfers" },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setSection(tab.id)}
              className={`rounded-lg px-4 py-2 text-sm font-medium transition ${
                section === tab.id
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {section === "manage" && (
        <form onSubmit={handleBulkSubmit} className="space-y-5">
          <div className="grid grid-cols-1 gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 md:grid-cols-3">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wide text-slate-500">
                Class Arm
              </label>
              <select
                value={manageArmId}
                onChange={(e) => setManageArmId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              >
                {classArms.map((arm) => (
                  <option key={arm.id} value={arm.id}>
                    {arm.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wide text-slate-500">
                Bulk Target Class Arm
              </label>
              <select
                value={bulkTargetArmId}
                onChange={(e) => setBulkTargetArmId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              >
                <option value="">-- Choose per student or bulk target --</option>
                {classArms.map((arm) => (
                  <option key={arm.id} value={arm.id}>
                    {arm.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex items-end justify-start md:justify-end">
              <button
                type="submit"
                disabled={submittingManage || !students.length}
                className="w-full rounded-lg bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50 md:w-auto"
              >
                {submittingManage
                  ? "Saving..."
                  : `Process Selected (${counts.selected})`}
              </button>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-xl border border-slate-200 bg-white p-3.5 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-xs text-slate-500">Pending</div>
              <div className="mt-1 text-xl font-bold">{counts.total}</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-3.5 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-xs text-slate-500">Eligible</div>
              <div className="mt-1 text-xl font-bold text-emerald-600">
                {counts.eligible}
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-3.5 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-xs text-slate-500">Below Criteria</div>
              <div className="mt-1 text-xl font-bold text-amber-600">
                {counts.repeating}
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-3.5 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-xs text-slate-500">Selected</div>
              <div className="mt-1 text-xl font-bold text-indigo-600">
                {counts.selected}
              </div>
            </div>
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm dark:divide-slate-800">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-800/70">
                <tr>
                  <th className="px-4 py-3">
                    <input
                      type="checkbox"
                      checked={
                        students.length > 0 &&
                        students.every((s) => Boolean(selectedIds[s.id]))
                      }
                      onChange={(e) => {
                        const checked = e.target.checked;
                        const next = {};
                        for (const s of students) next[s.id] = checked;
                        setSelectedIds(next);
                      }}
                    />
                  </th>
                  <th className="px-4 py-3">Student</th>
                  <th className="px-4 py-3">Annual Avg</th>
                  <th className="px-4 py-3">Subjects Passed</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Action</th>
                  <th className="px-4 py-3">Target Arm</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {loadingManage ? (
                  <tr>
                    <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                      Loading students...
                    </td>
                  </tr>
                ) : students.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                      No unprocessed active students in this class arm.
                    </td>
                  </tr>
                ) : (
                  students.map((s) => {
                    const action = rowActions[s.id] || "PROMOTE";
                    return (
                      <tr key={s.id}>
                        <td className="px-4 py-3">
                          <input
                            type="checkbox"
                            checked={Boolean(selectedIds[s.id])}
                            onChange={(e) =>
                              setSelectedIds((prev) => ({
                                ...prev,
                                [s.id]: e.target.checked,
                              }))
                            }
                          />
                        </td>
                        <td className="px-4 py-3">
                          <div className="font-medium">{studentName(s)}</div>
                          {s.admission_number && (
                            <div className="text-xs text-slate-500">
                              {s.admission_number}
                            </div>
                          )}
                        </td>
                        <td className="px-4 py-3 font-mono">
                          {s.evaluation?.overall_average ?? "0.00"}%
                        </td>
                        <td className="px-4 py-3">
                          {s.evaluation?.passed_subjects_count ?? 0}
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
                              s.evaluation?.eligible
                                ? "bg-emerald-100 text-emerald-800"
                                : "bg-amber-100 text-amber-800"
                            }`}
                          >
                            {s.evaluation?.status}
                          </span>
                          {(s.evaluation?.reasons || []).length > 0 && (
                            <ul className="mt-1 list-disc pl-4 text-xs text-rose-600">
                              {s.evaluation.reasons.map((r, idx) => (
                                <li key={idx}>{r}</li>
                              ))}
                            </ul>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <select
                            value={action}
                            onChange={(e) =>
                              setRowActions((prev) => ({
                                ...prev,
                                [s.id]: e.target.value,
                              }))
                            }
                            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                          >
                            <option value="PROMOTE">Promote</option>
                            <option value="REPEAT">Repeat</option>
                          </select>
                        </td>
                        <td className="px-4 py-3">
                          {action === "PROMOTE" ? (
                            <select
                              value={rowTargets[s.id] || ""}
                              onChange={(e) =>
                                setRowTargets((prev) => ({
                                  ...prev,
                                  [s.id]: e.target.value,
                                }))
                              }
                              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                            >
                              <option value="">
                                {bulkTargetArmId
                                  ? `Bulk Target (${
                                      classArms.find(
                                        (a) => String(a.id) === String(bulkTargetArmId)
                                      )?.label || "Selected"
                                    })`
                                  : "Select target arm..."}
                              </option>
                              {classArms.map((arm) => (
                                <option key={arm.id} value={arm.id}>
                                  {arm.label}
                                </option>
                              ))}
                            </select>
                          ) : (
                            <span className="text-xs italic text-slate-400">
                              Same arm
                            </span>
                          )}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </form>
      )}

      {section === "criteria" && (
        <form
          onSubmit={handleCriteriaSubmit}
          className="space-y-6 rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
        >
          <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-500">
                Class Arm
              </label>
              <select
                value={criteriaArmId}
                onChange={(e) => setCriteriaArmId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              >
                {classArms.map((arm) => (
                  <option key={arm.id} value={arm.id}>
                    {arm.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-500">
                Min Overall Average (%)
              </label>
              <input
                type="number"
                step="0.01"
                value={minOverallAvg}
                onChange={(e) => setMinOverallAvg(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-500">
                Min Subjects Passed
              </label>
              <input
                type="number"
                min="0"
                value={minSubjectsPassed}
                onChange={(e) => setMinSubjectsPassed(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-500">
                General Subject Pass Mark (%)
              </label>
              <input
                type="number"
                step="0.01"
                value={generalPassMark}
                onChange={(e) => setGeneralPassMark(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              />
            </div>
          </div>

          {loadingCriteria ? (
            <p className="text-sm text-slate-500">Loading subjects...</p>
          ) : (
            <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-800">
              <table className="min-w-full divide-y divide-slate-200 text-left text-sm dark:divide-slate-800">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-800/70">
                  <tr>
                    <th className="px-4 py-2.5">Core Subject</th>
                    <th className="px-4 py-2.5">Subject</th>
                    <th className="px-4 py-2.5">Pass Mark (%)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {subjectRows.map((row, idx) => (
                    <tr key={row.subject_id}>
                      <td className="px-4 py-2.5">
                        <input
                          type="checkbox"
                          checked={Boolean(row.is_core)}
                          onChange={(e) => {
                            const checked = e.target.checked;
                            setSubjectRows((prev) =>
                              prev.map((r, i) =>
                                i === idx ? { ...r, is_core: checked } : r
                              )
                            );
                          }}
                        />
                      </td>
                      <td className="px-4 py-2.5 font-medium">{row.subject_name}</td>
                      <td className="px-4 py-2.5">
                        <input
                          type="number"
                          step="0.01"
                          disabled={!row.is_core}
                          value={row.pass_mark}
                          onChange={(e) => {
                            const val = e.target.value;
                            setSubjectRows((prev) =>
                              prev.map((r, i) =>
                                i === idx ? { ...r, pass_mark: val } : r
                              )
                            );
                          }}
                          className="w-32 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-sm disabled:opacity-40 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={savingCriteria}
              className="rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {savingCriteria ? "Saving..." : "Save Criteria"}
            </button>
          </div>
        </form>
      )}

      {section === "transfer" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <form
            onSubmit={handleTransferSubmit}
            className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-2"
          >
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold uppercase text-slate-500">
                  Source Class Arm
                </label>
                <select
                  value={sourceArmId}
                  onChange={(e) => setSourceArmId(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                >
                  <option value="">Select source arm...</option>
                  {classArms.map((arm) => (
                    <option key={arm.id} value={arm.id}>
                      {arm.label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase text-slate-500">
                  Target Class Arm
                </label>
                <select
                  value={targetArmId}
                  onChange={(e) => setTargetArmId(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                >
                  <option value="">Select target arm...</option>
                  {classArms.map((arm) => (
                    <option key={arm.id} value={arm.id}>
                      {arm.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase text-slate-500">
                Reason (Optional)
              </label>
              <input
                type="text"
                value={transferReason}
                onChange={(e) => setTransferReason(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              />
            </div>

            <div className="max-h-72 overflow-y-auto rounded-lg border border-slate-200 p-3 dark:border-slate-800">
              {loadingTransfer ? (
                <p className="text-sm text-slate-500">Loading students...</p>
              ) : !sourceArmId ? (
                <p className="text-sm text-slate-500">
                  Choose a source class arm to list active students.
                </p>
              ) : transferStudents.length === 0 ? (
                <p className="text-sm text-slate-500">
                  No active students in this class arm.
                </p>
              ) : (
                <div className="space-y-2">
                  {transferStudents.map((st) => (
                    <label
                      key={st.id}
                      className="flex items-center justify-between rounded-md px-2 py-1.5 hover:bg-slate-50 dark:hover:bg-slate-800/60"
                    >
                      <span className="flex items-center gap-2.5 text-sm">
                        <input
                          type="checkbox"
                          checked={Boolean(transferSelected[st.id])}
                          onChange={(e) =>
                            setTransferSelected((prev) => ({
                              ...prev,
                              [st.id]: e.target.checked,
                            }))
                          }
                        />
                        <span>{studentName(st)}</span>
                      </span>
                      {st.admission_number && (
                        <span className="text-xs text-slate-500">
                          {st.admission_number}
                        </span>
                      )}
                    </label>
                  ))}
                </div>
              )}
            </div>

            <div className="flex justify-end">
              <button
                type="submit"
                disabled={submittingTransfer}
                className="rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {submittingTransfer ? "Transferring..." : "Transfer Selected"}
              </button>
            </div>
          </form>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <h3 className="text-sm font-semibold">Recent Transfers</h3>
            <div className="mt-3 space-y-3">
              {recentTransfers.length === 0 ? (
                <p className="text-xs text-slate-500">No recent transfers.</p>
              ) : (
                recentTransfers.map((t) => (
                  <div
                    key={t.id}
                    className="rounded-lg border border-slate-100 bg-slate-50 p-3 text-xs dark:border-slate-800 dark:bg-slate-800/50"
                  >
                    <div className="font-semibold">{t.student_name}</div>
                    <div className="mt-0.5 text-slate-600 dark:text-slate-400">
                      {t.from_arm} → {t.to_arm}
                    </div>
                    {t.reason && (
                      <div className="mt-1 italic text-slate-500">{t.reason}</div>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}