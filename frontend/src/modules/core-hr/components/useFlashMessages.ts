import { useCallback, useState } from "react";

/**
 * Success / error banner state where showing one message clears the other,
 * so a stale success banner never sits next to a newer error (and vice versa).
 */
export function useFlashMessages() {
  const [feedback, setFeedbackState] = useState<string | null>(null);
  const [errorMsg, setErrorState] = useState<string | null>(null);

  const setFeedback = useCallback((message: string | null) => {
    setFeedbackState(message);
    if (message) setErrorState(null);
  }, []);

  const setErrorMsg = useCallback((message: string | null) => {
    setErrorState(message);
    if (message) setFeedbackState(null);
  }, []);

  return { feedback, errorMsg, setFeedback, setErrorMsg };
}
