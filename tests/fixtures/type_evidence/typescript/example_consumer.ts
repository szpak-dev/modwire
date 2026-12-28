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
