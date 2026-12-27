// G144 (P11.8's ACCEPT: "a planted `any` in packages/ui fails tsc's strict check for the package") - strict alone passes
// an `any` a person writes, so the package says it to the type checker: every component this package exports is read
// here, and one whose props, or any one of its props, is `any` makes this file (and the app's build, which reads it
// through index.tsx) fail tsc with the component's and the prop's names. Types only: nothing of it is shipped.
type IsAny<T> = 0 extends 1 & T ? true : false;
//  React's own types give one RDFa attribute, `inlist`, as `any`; it is React's, not this package's
type AnyProp<P> = { [K in keyof P]-?: IsAny<P[K]> extends true ? K : never }[Exclude<keyof P, 'inlist'>];
type AnyIn<M> = {
  [K in keyof M]: M[K] extends (props: infer P) => unknown
    ? IsAny<P> extends true ? K : P extends object ? [AnyProp<P>] extends [never] ? never : [K, AnyProp<P>] : never
    : never
}[keyof M];
type None<T extends never> = T;

export type UiIsTyped = None<AnyIn<typeof import('./index')>>;
