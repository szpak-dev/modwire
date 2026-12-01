class ExampleDefault
  public
  def initialize_copy; end
end
class ExampleOverride
  def initialize_copy; end
  public :initialize_copy
end
class ExampleSingleton
  def self.initialize_copy; end
end
class ExampleSingletonScope
  class << self
    def initialize_copy; end
  end
end
