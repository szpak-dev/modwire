import { ExampleItem as ExampleAlias } from "./example_provider";

export class ExampleResult {}

export function example_shadow<ExampleAlias>(exampleValue: ExampleAlias): ExampleAlias {
    return exampleValue;
}

export function example_types(
    exampleOrdered: (exampleItem: ExampleAlias, exampleResult: ExampleResult) => ExampleAlias,
    exampleEmpty: () => ExampleResult,
    examplePairs: [ExampleAlias, ExampleAlias]
): Map<ExampleAlias, Array<ExampleResult>> {
    return new Map();
}

export function example_explicit(exampleInput: void, exampleCallback: (exampleArg: void) => (void)): (void) {}
export function example_missing() { return undefined; }
export function example_named(): Void { throw new Error(); }
export function example_union(): ExampleResult | void {}
export function example_generic(): Promise<void> { throw new Error(); }
export function example_never(): never { throw new Error(); }

export interface ExampleSignatures {
    (): void;
    new (): void;
    [exampleKey: string]: void;
}

export class ExampleAccess {
    get exampleGetter(): void { return; }
}
