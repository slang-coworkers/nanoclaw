# Problem Description

When a developer wants to hard-code the conformance ID values used by types conforming to an interface, they run into two inconveniences:

- The numeric ID value for a conformance can only be specified via the Slang compilation API (or obscure command-line options, IIRC).

- If the application fails to set a numeric ID value for some conformance, rather than issue an error the Slang compiler will synthesize and assign a value to that conformance automatically and silently.

The core problem is that the developer has to coordinate logic in multiple places (between their Slang codebase and the host code that compiles it) to achieve the desired results, and it is easy to forget to make some change in all the required places (potentially resulting in silent misbehavior).

# Preferred Solution

Two new (experimental) attributes should be added, to allow an application to specify conformance ID  values at front-end compile time, and to allow an interface to enforce that all conformances must have a compile-time-specified ID.

The following example shows the proposed new attributes:

```slang
enum LightTypeID { Point, Spot, ... } 

[__RequiresExplicitConformanceIDs]
interface ILight
{ ... }


struct PointLight :
    [__ConformanceID(LightTypeID.Point)] ILight
{ ... }

struct SpotLight { ... }

extention SpotLight :
    [__ConformanceID(LightTypeID.Spot)] ILight
{ ... }
```

A `[__ConformanceID(...)]` attribute may be attached to a declaration of an interface conformance (immediately before the name of the interface being conformed to). It accepts a single argument that may be either an integer value or a value of an `enum` type. The argument expression must be a (front-end) compile-time constant, and will be used as the conformance ID for that conformance.

The `[__RequiresExplicitConformanceIDs]` attribute may be applied to an `interface` declaration, and indicates that at any conformances declared for that interface *must* have an attached `[__ConformanceID(...)]` attribute.
An error is diagnosed when a conformance for an interface that `[__RequiresExplicitConformanceIDs]` doesn't have an explicit `[__ConformanceID(...)]`.
Note that the converse isn't true: a conformance is allowed to have an explicit `[__ConformanceID(...)]` even if the interface being conformed to doesn't have `[__RequiresExplicitConformanceIDs]`.

The compiler can make a best-effort check to ensure that conformance IDs for a given interface don't collide, but should *not* try to provide a guarantee that it will statically detect and diagnose all possible cases where a user might have assigned the same conformance ID to multiple conformances.

Note that a `[__ConformanceID(...)]` attribute attaches to the *conformance* being declared, and not to the surrounding type or `extension` declaration. In particular, if a single type conforms to multiple interfaces, it may explicitly specify a (potentially distinct) conformance ID value for each of those conformances.

Interface refinement creates some subtle cases:

```slang
[__RequiresExplicitConformanceIDs]
interface IBase {}

// is this allowed?
interface IRefined : IBase {}

// does this error?
struct Foo : IRefined {} 

// is this allowed? what does it mean?
struct Bar : [__ConformanceID(99)] IRefined {}
```

I haven't had time to think very deeply about these interactions, so the following are my first-pass dispositions:

- If an `interface` declaration refines an interface that `[__RequiresExplicitConformanceIDs]`, then it must also have `[__RequiresExplicitConformanceIDs]`, or an error is diagnosed. This restriction could conceivably be relaxed, but it is safest to start with it as restrictive as possible.

  The definition of `IRefined` in the example above would need a `[__RequiresExplicitConformanceIDs]` to compile without error.

- As a result of the previous choice, the declaration of `struct Foo : IRefined` would already be an error, since `IRefined` would need an explicit conformance ID.

  If we relaxed the restriction on refined interfaces, then we would need to diagnose an error on the declaration of `Foo` anyway, noting that it *transitively* conforms to an interface that requires an explicit conformance ID.

- The declaration of `Bar` as given should be an error (at least at first). When a type or extension declares a conformance to an interface that transitively refines some base interface `IBase` with `[__RequiresExplicitConformanceIDs]`, then there must already have been an explicit conformance declaration for `IBase` - either earlier in the bases clause for the type/extension declaration itself, or on some existing type/extension declaration that is visible to the declaration.

  Basically, if an interface requires an explicit conformance ID, then there must always be a conformance declaration that refers to that interface directly (and thus specifies the ID canonically), and any conformances to refined interfaces must be able to find and refer to that pre-existing base conformance.

To simplify all of this handling, a first-pass implementation could just ban interfaces from refining an interface with `[__RequiresExplicitConformanceIDs]`.

# Alternative Solutions

One "clever" alternative would be to have `[__RequiresExplicitConformanceIDs]` accept a type argument, indicating the expected type for conformance IDs (an `enum` type). Then the user would need to write something like:

```slang
[__RequiresExplicitConformanceIDs<LightTypeID>()]
interface ILight
{ ... }
```

Then the compiler would be expected to check that any corresponding `[__ConformanceID(...)]` attributes provide an argument value that matches the conformance-ID type for the interface.

This option could be considered down the line, as we refine this feature, but it doesn't seem essential for a first-pass version.

