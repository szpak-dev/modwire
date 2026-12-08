export enum ExampleValues {
    EXAMPLE_INT = 5,
    EXAMPLE_STRING = 'example',
}
export enum ExampleAutomatic {
    EXAMPLE_FIRST,
    EXAMPLE_SECOND,
}
export class ExampleOrdinary {
    static EXAMPLE_INT: number = 5;
    static EXAMPLE_STRING: string = 'example';
}
export function exampleTuples(
    exampleEmpty: [],
    exampleFixed: [number, string],
    exampleRepeated: [...number[]],
    exampleNested: [[...string[]], [number, string]],
    exampleArray: number[],
) {}
