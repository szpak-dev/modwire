namespace ExampleScope {
  export enum ExampleMode { EXAMPLE_FIRST }
  export enum ExampleMode { EXAMPLE_SECOND = 2 }
  export type ExampleOrdinary = number;
}
import ExampleAlias = ExampleScope.ExampleMode;
interface ExampleFields {
  example_many: ExampleScope.ExampleMode.EXAMPLE_FIRST | ExampleAlias.EXAMPLE_SECOND;
  example_ordinary: ExampleScope.ExampleOrdinary;
}
