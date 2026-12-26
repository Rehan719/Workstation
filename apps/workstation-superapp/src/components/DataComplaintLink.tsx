// G176 (FU-9334) - the one link to the page that takes a complaint about how a person's data is used, drawn wherever
// their data or a privacy notice is spoken of: Settings, the support page, the sign-in page (a person with no account is
// sent there) and beside the community's privacy notice. Each page writes the address itself, so the page registry's guard sees who links it. Not a router link: it is drawn
// outside a router too.
import React from 'react';

export const DataComplaintLink: React.FC<{ to: '/data-complaint' }> = ({ to }) => (
  <a href={to} data-testid="data-complaint-link" className="inline-block py-1 underline text-info font-bold">
    Complain about how your data is used
  </a>
);
