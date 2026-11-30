// AQR3's vocabulary-controlled booleans (SPL Hotspot, SPL Supersite, ARZ
// FixedMeasurementReduction, CAM IsExceedance, CAM CorrectionFlag) take Y, N or X,
// where X means "Not applicable" (4sFera, 2026-11-25). The API stores and returns the
// code; core/reporting/aqr3/yesno.py is the server side of this.
export const YES_NO_NA = [
  { value: "Y", label: "Yes" },
  { value: "N", label: "No" },
  { value: "X", label: "Not applicable" }
];

// The same, with an empty choice for columns where NULL means unknown or unset.
export const yesNoNaOrEmpty = (emptyLabel = "— not set —") =>
  [{ value: null, label: emptyLabel }, ...YES_NO_NA];

const LABELS = { Y: "Yes", N: "No", X: "Not applicable", true: "Yes", false: "No" };
export const yesNoNaLabel = (v) => (v === null || v === undefined || v === "" ? "—" : LABELS[v] ?? String(v));
