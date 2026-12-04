'use client';

import { useEffect, useState } from 'react';

/**
 * Wrapper component that dynamically loads Agentation only in development
 * This handles the case where the package might not be installed yet
 */
export function AgentationWrapper() {
  const [AgentationComponent, setAgentationComponent] = useState<any>(null);

  useEffect(() => {
    // Only load in development mode
    if (process.env.NODE_ENV === 'development') {
      try {
        import('agentation').then((mod) => {
          if (mod.Agentation) {
            setAgentationComponent(() => mod.Agentation);
          }
        });
      } catch (error) {
        // Silently fail if agentation is not installed
        console.debug('Agentation not available');
      }
    }
  }, []);

  if (!AgentationComponent) return null;

  return <AgentationComponent />;
}
