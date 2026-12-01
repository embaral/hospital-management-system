import { HttpErrorResponse } from '@angular/common/http';

// Turns an API error ({"error": {"message", "details"}}) into a sentence for the UI.
export function errorMessage(err: unknown): string {
  if (err instanceof HttpErrorResponse) {
    if (err.status === 0) {
      return "Can't reach the server. Check your connection and try again.";
    }
    const apiError = err.error?.error;
    const details = apiError?.details as Record<string, string[]> | undefined;
    if (details) {
      const [field, messages] = Object.entries(details)[0];
      return `${field}: ${[messages].flat()[0]}`;
    }
    if (apiError?.message) {
      return apiError.message;
    }
  }
  return 'Something went wrong. Please try again.';
}
