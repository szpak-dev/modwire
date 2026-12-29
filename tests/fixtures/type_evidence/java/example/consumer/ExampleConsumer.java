package example.consumer;

import example.provider.ExampleBox;
import java.util.List;

class ExampleConsumer {
    ExampleBox<ExampleConsumer> exampleShort;
    example.provider.ExampleBox<ExampleConsumer> exampleQualified;
    List<String> exampleExternal;
    java.util.List<String> exampleExternalQualified;
    ExampleBox<? extends ExampleConsumer> exampleUpper;
    ExampleBox<? super ExampleConsumer> exampleLower;
    ExampleBox<?> exampleUnbounded;

    <ExampleBox> ExampleBox exampleShadow(ExampleBox exampleValue) {
        return exampleValue;
    }

    ExampleConsumer() {}
    void example_explicit() {}
    Void example_named() { return null; }
    java.lang.Void example_qualified() { return null; }
    ExampleConsumer example_value() { return this; }
}
