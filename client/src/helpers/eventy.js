import mitt from "mitt";
const emitter = mitt();

// Counted on the bus rather than in showMessage(), so plugins that emit are included.
let message = 0;
emitter.on("showMessage", () => message++);
let requests = 0;

const Eventy = {
  showProgress: () => {
    requests++;
    emitter.emit("showProgress");
  },
  // The bar goes away when the last of the running requests has finished.
  hideProgress: (ms = 500) => {
    setTimeout(() => {
      requests = Math.max(0, requests - 1);
      if (requests === 0) emitter.emit("hideProgress");
    }, ms);
  },
  failProgress: (s) => {
    emitter.emit("failProgress", s);
    Eventy.hideProgress(2000);
  },
  showMessage: (msg, type) => {
    emitter.emit("showMessage", { msg, type });
  },
  // Hides the message on screen now; one shown in the meantime stays.
  hideMessage: (ms = 0) => {
    const shown = message;
    setTimeout(() => {
      if (shown === message) emitter.emit("hideMessage");
    }, ms);
  },
  showHideMessage: (msg, type, duration = 5000) => {
    emitter.emit("showMessage", { msg, type });
    Eventy.hideMessage(duration);
  },
  listen: (e, f) => {
    emitter.on(e, f);
  },
  off: (e, f) => {
    emitter.off(e, f);
  },
  emit: (e, f) => {
    emitter.emit(e, f);
  }
};
export default Eventy;
