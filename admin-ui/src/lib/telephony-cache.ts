/**
 * Telephony Cache Management
 *
 * Utilities to clear cached agent configurations in the telephony service.
 * Call these after updating agent settings to make changes take effect immediately
 * without requiring a service restart.
 *
 * Admin UI runs on port 3100. This URL is the telephony service's HTTP port (default 8082)
 * where /cache/clear and /cache/status are served.
 */
const TELEPHONY_ADMIN_URL =
  process.env.NEXT_PUBLIC_TELEPHONY_ADMIN_URL || "http://localhost:8082";

export interface CacheClearResult {
  success: boolean;
  message?: string;
  agent?: string;
  cleared?: number;
  error?: string;
}

/**
 * Clear cached configuration for a specific agent or all agents.
 * This forces the telephony service to reload:
 * - System instructions
 * - VMN mappings
 * - Webhook endpoints
 * - Doctor profiles / agent-specific data
 *
 * @param agentSlug - Agent slug (e.g., "artemis", "giva"), or undefined for all agents
 * @returns Promise with result status
 */
const CACHE_CLEAR_TIMEOUT_MS = 3000; // Don't block save if telephony is down

export async function clearTelephonyCache(
  agentSlug?: string
): Promise<CacheClearResult> {
  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), CACHE_CLEAR_TIMEOUT_MS);
    const response = await fetch(`${TELEPHONY_ADMIN_URL}/cache/clear`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ agent: agentSlug }),
      signal: controller.signal,
    });
    clearTimeout(timeoutId);

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }

    const result = await response.json();
    const success =
      result?.status === "success" || result?.success === true;
    return {
      success,
      message:
        result?.message ||
        (success
          ? "Telephony cache cleared"
          : "Telephony cache clear returned non-success status"),
      agent: result?.agent,
      cleared: result?.cleared,
      error: success ? undefined : result?.error,
    };
  } catch (error) {
    console.error("[telephony-cache] Failed to clear cache:", error);
    return {
      success: false,
      error: error instanceof Error ? error.message : String(error),
    };
  }
}

/**
 * Get the current cache status (which agents are cached).
 * Useful for debugging and monitoring.
 */
export async function getTelephonyCacheStatus(): Promise<{
  cached_agents: string[];
  count: number;
} | null> {
  try {
    const response = await fetch(`${TELEPHONY_ADMIN_URL}/cache/status`);

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }

    return await response.json();
  } catch (error) {
    console.error("[telephony-cache] Failed to get cache status:", error);
    return null;
  }
}
