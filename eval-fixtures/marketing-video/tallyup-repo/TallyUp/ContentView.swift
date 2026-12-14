import SwiftUI

struct ContentView: View {
    @State private var count = 0
    var body: some View {
        Button("\(count)") { count += 1 }
            .font(.system(size: 96, weight: .bold))
            .tint(Color.accentColor)
    }
}
