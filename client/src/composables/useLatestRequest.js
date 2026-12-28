/**
 * Keeps a slow answer from replacing a newer one. Each call to `next()` returns a
 * function that says whether that request is still the latest:
 *
 *   const isLatest = latest.next();
 *   const rows = await Service.get(year);
 *   if (!isLatest()) return;
 */
export default function useLatestRequest() {
  let current = 0;
  return {
    next: () => {
      const id = ++current;
      return () => id === current;
    }
  };
}
