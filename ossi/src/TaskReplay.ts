/**
 * TaskReplay.ts
 *
 * Provides a helper to enforce idempotency for a generic browser form retry scenario.
 * Returns the same UUID for identical payloads during retries, and a fresh UUID when
 * the payload changes. Resets after success or cancel.
 */

type Payload = {
  title: string;
  due_date: string;
  owner_id: string;
  priority: string;
};

type TaskReplay = {
  keyFor(payload: Payload): string;
  clear(): void;
};

export function createTaskReplay(): TaskReplay {
  let fingerprint: string | null = null;
  let currentUUID: string | null = null;

  return {
    keyFor(payload: Payload): string {
      // Ordered tuple of fields for deterministic fingerprint
      const fields = [
        payload.title,
        payload.due_date,
        payload.owner_id,
        payload.priority,
      ];

      const newFingerprint = JSON.stringify(fields);

      if (fingerprint === newFingerprint && currentUUID) {
        return currentUUID; // Same payload → same UUID (idempotency)
      }

      // New payload or initial call → generate fresh UUID
      fingerprint = newFingerprint;
      currentUUID = crypto.randomUUID();
      return currentUUID;
    },

    clear(): void {
      fingerprint = null;
      currentUUID = null;
    },
  };
}
