//  @workstation/auth held a Firebase client that nothing imported (no file of apps/, packages/ or scripts/ names this
//  package); the pages sign in through the platform's own routes. Its firebase dependency was removed in W2706, on
//  the Owner's ruling of 6 Dec 2026, and this module exports nothing.
export {};
