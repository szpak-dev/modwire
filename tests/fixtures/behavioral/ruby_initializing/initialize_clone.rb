class ExampleDefault
  public
  def initialize_clone; end
end
class ExampleOverride
  def initialize_clone; end
  public :initialize_clone
end
class ExampleSingleton
  def self.initialize_clone; end
end
class ExampleSingletonScope
  class << self
    def initialize_clone; end
  end
end
