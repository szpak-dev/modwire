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
}
