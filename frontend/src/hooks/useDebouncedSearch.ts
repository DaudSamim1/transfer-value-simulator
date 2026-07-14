import { useEffect, useRef, useState } from "react";

const DEFAULT_DELAY_MS = 400;
const MIN_QUERY_LENGTH = 2;

interface UseDebouncedSearchOptions<T> {
  /** The live input value (updates on every keystroke). */
  query: string;
  /** Called with the trimmed query once debounce fires. Return a promise. */
  search: (q: string, signal: AbortSignal) => Promise<T>;
  /** Debounce delay in ms. Default 400. */
  delayMs?: number;
  /** Minimum trimmed length before searching. Default 2. */
  minLength?: number;
}

interface UseDebouncedSearchResult<T> {
  results: T;
  loading: boolean;
  error: string | null;
  /** True once the user has typed a query long enough to search. */
  searched: boolean;
}

/**
 * Debounced search: the API is only called after the user pauses typing.
 * In-flight requests are aborted when the query changes so stale responses
 * never overwrite newer results.
 */
export function useDebouncedSearch<T>(
  initial: T,
  options: UseDebouncedSearchOptions<T>
): UseDebouncedSearchResult<T> {
  const {
    query,
    search,
    delayMs = DEFAULT_DELAY_MS,
    minLength = MIN_QUERY_LENGTH,
  } = options;

  const [results, setResults] = useState<T>(initial);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [searched, setSearched] = useState(false);

  // Keep the latest search fn in a ref so the effect doesn't re-run when
  // the caller passes an inline arrow on every render.
  const searchRef = useRef(search);
  searchRef.current = search;

  useEffect(() => {
    const trimmed = query.trim();

    if (trimmed.length < minLength) {
      setResults(initial);
      setLoading(false);
      setError(null);
      setSearched(false);
      return;
    }

    setSearched(true);
    setLoading(true);
    setError(null);

    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => {
      searchRef
        .current(trimmed, controller.signal)
        .then((data) => {
          if (!controller.signal.aborted) {
            setResults(data);
            setError(null);
          }
        })
        .catch((e: unknown) => {
          if (controller.signal.aborted) return;
          setError(e instanceof Error ? e.message : "Search failed.");
        })
        .finally(() => {
          if (!controller.signal.aborted) setLoading(false);
        });
    }, delayMs);

    return () => {
      window.clearTimeout(timeoutId);
      controller.abort();
    };
  }, [query, delayMs, minLength, initial]);

  return { results, loading, error, searched };
}
