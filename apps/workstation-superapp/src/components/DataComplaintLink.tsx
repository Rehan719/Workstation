// G176 (FU-9334) - the one link to the page that takes a complaint about how a person's data is used, drawn wherever
// their data or a privacy notice is spoken of: Settings, the support page, the sign-in page (a person with no account is
// sent there) and beside the community's privacy notice. An address, not a router link: it is drawn outside a router too.
import React from 'react';

export const DATA_COMPLAINT_PAGE = '/data-complaint';

export const DataComplaintLink: React.FC<{ className?: string }> = ({ className = '' }) => (
  <a href={DATA_COMPLAINT_PAGE} data-testid="data-complaint-link" className={`underline text-info font-bold ${className}`}>
    Complain about how your data is used
  </a>
);
