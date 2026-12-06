import { useQuery } from '@tanstack/react-query';

import { documentUploadRules, getDocumentTypes } from './knowledge';

/**
 * Knowledge indexing 1.6: the dropzone's rules, from the server's supported
 * types. Fetched once per session — the table only changes with a release —
 * and the built-in constants stand in until it arrives or if it cannot.
 */
export function useDocumentUploadRules() {
  const served = useQuery({
    queryKey: ['kb-document-types'],
    queryFn: getDocumentTypes,
    staleTime: Infinity,
    retry: false,
  });
  return documentUploadRules(served.data);
}
