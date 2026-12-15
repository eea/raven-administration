import { Upload } from "../../../helpers/request";

const Service = {
  // background=1: the API answers at once (202, import_id) and imports in the background.
  upload: async (data) => Upload("/api/imports/observations", data)
};

export default Service;
