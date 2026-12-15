import axios from "axios";
import { Get } from "../../../helpers/request";

const url = ({ kind, includeLogger }) => {
  const q = new URLSearchParams({ limit: "1000" });
  if (kind) q.set("kind", kind);
  if (includeLogger) q.set("include_logger", "1");
  return `/api/imports/log?${q}`;
};

const Service = {
  list: async (opts) => Get(url(opts)),
  // For the auto-refresh while an import runs: no progress bar, no error popup.
  listQuiet: async (opts) => (await axios.get(url(opts))).data
};

export default Service;
