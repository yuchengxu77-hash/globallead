# Local, synthetic pages. No remote asset is loaded or requested.
PAGES = {
    "/": """<!doctype html><html lang="en"><head><title>GlobalLead Fixture</title></head><body>
        <nav><a href="/about">About Us</a><a href="/products">Products</a><a href="/contact">Contact</a>
        <a href="/account">Account</a><a href="https://outside.invalid/about">Outside</a></nav>
        <main><h1>GlobalLead Fixture</h1>
        <p>GlobalLead Fixture manufactures automotive aftermarket components for industrial distribution.
        Our product range includes braking and suspension components for fleet maintenance programs.</p>
        <p>This fictional company publishes product information for demonstration and test verification only.</p>
        </main></body></html>""",
    "/about": """<!doctype html><html lang="en"><body><main><h1>About Us</h1>
        <p>GlobalLead Fixture is based in Germany and manufactures automotive components for industrial distribution.
        Our engineering team develops replacement parts for fleet maintenance and aftermarket supply.</p>
        <p>We maintain product documentation and supply vehicle component datasheets for fictional business customers.</p>
        </main></body></html>""",
    "/products": """<!doctype html><html lang="en"><body><main><h1>Products</h1>
        <p>Our automotive product line includes replacement components for vehicle braking and suspension.
        These fictional examples demonstrate how individual product categories can be linked to the source.</p>
        <ul><li>Brake components</li><li>Suspension parts</li><li>Engine components</li></ul>
        <section class="services"><ul><li>Engineering support</li></ul></section>
        </main></body></html>""",
    "/contact": """<!doctype html><html lang="en"><body><main><h1>Contact</h1>
        <p>Business enquiries can be submitted through our fictional corporate support page. This fixture
        intentionally includes no contact details for ingestion into the enterprise data store.</p>
        </main><form><input value="person@example.invalid"></form></body></html>""",
}
